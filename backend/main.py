import os
import json
import httpx
from fastapi import FastAPI, Depends, HTTPException, status, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from typing import Generator, List, Dict, Any

from database import engine, Base, get_db
import models
import schemas
from inference.ollama_client import OllamaClient
from inference.cloud_client import CloudClient
from router_agent import RouterAgent
from analyzers.cache import SemanticCache

from prometheus_client import Counter, Gauge, Histogram, generate_latest, CONTENT_TYPE_LATEST, REGISTRY

# Safety helpers to avoid double metric declaration errors in development hot-reloads
def get_or_create_counter(name: str, documentation: str, labelnames: list = []):
    if name in REGISTRY._names_to_collectors:
        return REGISTRY._names_to_collectors[name]
    return Counter(name, documentation, labelnames)

def get_or_create_histogram(name: str, documentation: str, buckets: list):
    if name in REGISTRY._names_to_collectors:
        return REGISTRY._names_to_collectors[name]
    return Histogram(name, documentation, buckets=buckets)

routing_counter = get_or_create_counter("inferflow_routing_decisions_total", "Total routing decisions count", ["path"])
tokens_saved_counter = get_or_create_counter("inferflow_tokens_saved_total", "Total tokens saved by using local model or cache")
cost_saved_counter = get_or_create_counter("inferflow_cost_saved_total", "Total inference cost saved compared to remote-only path")
latency_histogram = get_or_create_histogram("inferflow_latency_seconds", "Distribution of routing request latency in seconds", buckets=[0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0])


app = FastAPI(title="InferFlow Backend", version="1.0.0")

# Setup CORS to allow Next.js frontend to communicate
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # For local development, allow all origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Settings persistence file
SETTINGS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".settings.json")

def load_settings() -> Dict[str, Any]:
    default_settings = {
        "fireworks_api_key": os.getenv("FIREWORKS_API_KEY", ""),
        "openai_api_key": os.getenv("OPENAI_API_KEY", ""),
        "confidence_threshold": 0.50,
        "privacy_threshold": "warning",  # warning or critical
        "cost_weight": 0.40,
        "latency_weight": 0.30,
        "quality_weight": 0.30
    }
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r") as f:
                saved = json.load(f)
                default_settings.update(saved)
        except Exception:
            pass
    return default_settings

def save_settings(settings: Dict[str, Any]):
    try:
        with open(SETTINGS_FILE, "w") as f:
            json.dump(settings, f, indent=2)
    except Exception as e:
        print(f"Error saving settings: {e}")

# Initialize DB tables
Base.metadata.create_all(bind=engine)

@app.on_event("startup")
async def startup_event():
    print("InferFlow FastAPI Backend started successfully.")

@app.post("/api/route")
async def route_query(request: schemas.RouteRequest, db: Session = Depends(get_db)):
    """
    Core routing API. Stream responses back to the client as JSON lines,
    analyzing and choosing the model in real time.
    """
    settings = load_settings()
    
    # Initialize clients with latest API keys and model configurations
    ollama_client = OllamaClient(
        model=settings.get("local_model") or os.getenv("LOCAL_MODEL_NAME", "gemma4:e2b")
    )
    cloud_client = CloudClient(
        fireworks_key=settings.get("fireworks_api_key"),
        openai_key=settings.get("openai_api_key"),
        fireworks_model=settings.get("fireworks_model"),
        openai_model=settings.get("openai_model")
    )
    
    router = RouterAgent(
        ollama_client=ollama_client,
        cloud_client=cloud_client,
        confidence_threshold=settings.get("confidence_threshold", 0.5),
        privacy_threshold=settings.get("privacy_threshold", "warning")
    )

    async def stream_generator():
        meta = None
        full_text = ""
        final_summary = None

        # Convert schemas.ChatMessage objects to raw dicts for history
        history_list = []
        if request.history:
            for h in request.history:
                history_list.append({"role": h.role, "content": h.content})

        try:
            async for chunk in router.route_and_execute(
                prompt=request.prompt,
                preference=request.optimization_preference,
                use_cache=request.use_cache,
                history=history_list,
                db=db
            ):
                if chunk["type"] == "meta":
                    meta = chunk
                    # Send metadata chunk
                    yield json.dumps(chunk) + "\n"
                elif chunk["type"] == "content":
                    full_text += chunk["text"]
                    yield json.dumps(chunk) + "\n"
                elif chunk["type"] == "final":
                    final_summary = chunk
                    
                    # Persist log to DB immediately before final yield
                    log_id = None
                    if meta:
                        try:
                            from analyzers.cost_estimator import CostEstimator
                            cost_est = CostEstimator.estimate_costs(request.prompt, meta.get("complexity", "medium"), "general")
                            est_cloud_cost = cost_est["cloud"]["total_cost"]

                            log = models.RoutingLog(
                                prompt=request.prompt,
                                response=final_summary.get("full_response", ""),
                                routing_path=meta.get("routing_path", "local"),
                                routing_reason=meta.get("routing_reason", ""),
                                privacy_level=meta.get("privacy_level", "safe"),
                                complexity=meta.get("complexity", "medium"),
                                confidence=meta.get("confidence", 0.5),
                                prompt_tokens=final_summary.get("prompt_tokens", 0),
                                completion_tokens=final_summary.get("completion_tokens", 0),
                                estimated_cost=est_cloud_cost,
                                actual_cost=final_summary.get("actual_cost", 0.0),
                                estimated_latency=meta.get("estimated_latency", 0.0),
                                actual_latency=final_summary.get("actual_latency", 0.0),
                                cpu_utilization=final_summary.get("cpu_utilization", 0.0),
                                memory_utilization=final_summary.get("memory_utilization", 0.0)
                            )
                            db.add(log)
                            db.commit()
                            db.refresh(log)
                            log_id = log.id

                            # Update Prometheus Metrics
                            routing_counter.labels(path=meta.get("routing_path", "local")).inc()
                            cost_saved_req = max(0.0, est_cloud_cost - final_summary.get("actual_cost", 0.0))
                            if cost_saved_req > 0:
                                cost_saved_counter.inc(cost_saved_req)
                            
                            if meta.get("routing_path") in ["local", "cache"]:
                                tokens_saved_req = log.prompt_tokens + log.completion_tokens
                                tokens_saved_counter.inc(tokens_saved_req)
                            
                            latency_histogram.observe(final_summary.get("actual_latency", 0.0))

                            # Write to semantic cache if it was local or cloud inference (not hit itself)
                            if request.use_cache and meta.get("routing_path") in ["local", "cloud"]:
                                cache = SemanticCache(ollama_client)
                                await cache.set(request.prompt, final_summary.get("full_response", ""), db)
                        except Exception as ex:
                            print(f"Error saving execution log during stream: {ex}")

                    chunk["log_id"] = log_id
                    # We send this last
                    yield json.dumps(chunk) + "\n"
        except Exception as e:
            # Yield error chunk
            yield json.dumps({"type": "error", "message": str(e)}) + "\n"
            return

    return StreamingResponse(stream_generator(), media_type="text/event-stream")

@app.get("/api/stats", response_model=schemas.StatsResponse)
def get_stats(db: Session = Depends(get_db)):
    """Computes aggregated transaction metrics and token savings."""
    logs = db.query(models.RoutingLog).all()
    
    total = len(logs)
    local = sum(1 for l in logs if l.routing_path == "local")
    cloud = sum(1 for l in logs if l.routing_path == "cloud")
    hybrid = sum(1 for l in logs if l.routing_path == "hybrid")
    cache = sum(1 for l in logs if l.routing_path == "cache")

    total_tokens = sum(l.prompt_tokens + l.completion_tokens for l in logs)
    # Saved tokens: any tokens served locally or from cache
    tokens_saved = sum(l.prompt_tokens + l.completion_tokens for l in logs if l.routing_path in ["local", "cache"])
    
    total_cost = sum(l.actual_cost for l in logs)
    # Saved cost = sum of cloud cost if ALL went to cloud - actual costs
    cost_saved = sum(l.estimated_cost for l in logs) - total_cost
    if cost_saved < 0:
        cost_saved = 0.0

    avg_latency = sum(l.actual_latency for l in logs) / total if total > 0 else 0.0
    
    local_logs = [l for l in logs if l.routing_path in ["local", "cache"]]
    avg_local_latency = sum(l.actual_latency for l in local_logs) / len(local_logs) if local_logs else 0.0
    
    cloud_logs = [l for l in logs if l.routing_path in ["cloud", "hybrid"]]
    avg_cloud_latency = sum(l.actual_latency for l in cloud_logs) / len(cloud_logs) if cloud_logs else 0.0

    # Read current CPU metrics
    import psutil
    cpu = psutil.cpu_percent(interval=None)
    memory = psutil.virtual_memory().percent

    return {
        "total_queries": total,
        "path_distribution": {
            "local": local,
            "cloud": cloud,
            "hybrid": hybrid,
            "cache": cache
        },
        "total_tokens": total_tokens,
        "tokens_saved": tokens_saved,
        "total_cost": round(total_cost, 6),
        "cost_saved": round(cost_saved, 6),
        "avg_latency": round(avg_latency, 2),
        "avg_local_latency": round(avg_local_latency, 2),
        "avg_cloud_latency": round(avg_cloud_latency, 2),
        "cpu_utilization": cpu,
        "memory_utilization": memory
    }

@app.post("/api/feedback", response_model=schemas.FeedbackResponse)
def post_feedback(request: schemas.FeedbackRequest, db: Session = Depends(get_db)):
    """Saves user rating. Updates routing thresholds if feedback is poor."""
    log = db.query(models.RoutingLog).filter(models.RoutingLog.id == request.log_id).first()
    if not log:
        raise HTTPException(status_code=404, detail="Log entry not found")

    log.rating = request.rating
    log.feedback_text = request.feedback_text
    
    feedback = models.FeedbackLog(
        log_id=request.log_id,
        rating=request.rating,
        feedback_text=request.feedback_text
    )
    db.add(feedback)
    
    # LEARNING LOOP:
    # If user rates down (rating = 0) a query that was routed to LOCAL, 
    # it implies local Gemma 4 wasn't sufficient.
    # We should adjust the confidence threshold slightly higher so future medium/hard prompts escalate.
    adjust_msg = ""
    if request.rating == 0 and log.routing_path == "local":
        settings = load_settings()
        curr_thresh = settings.get("confidence_threshold", 0.5)
        # Increase threshold by 0.05 (cap at 0.85) to force more cloud escalation
        new_thresh = min(0.85, curr_thresh + 0.05)
        settings["confidence_threshold"] = round(new_thresh, 2)
        save_settings(settings)
        adjust_msg = f" (Confidence threshold dynamically increased from {curr_thresh} to {settings['confidence_threshold']} to optimize routing precision)"

    db.commit()

    return {
        "status": "success",
        "message": f"Feedback successfully logged{adjust_msg}."
    }

@app.get("/api/logs", response_model=List[schemas.RouteResponse])
def get_logs(db: Session = Depends(get_db)):
    """Returns the history of routed queries."""
    return db.query(models.RoutingLog).order_by(models.RoutingLog.timestamp.desc()).limit(100).all()

@app.get("/api/settings")
def get_settings():
    """Returns current active settings configuration."""
    return load_settings()

@app.post("/api/settings")
def update_settings(request: schemas.SettingsUpdateRequest):
    """Updates settings variables."""
    settings = load_settings()
    
    update_data = request.dict(exclude_unset=True)
    settings.update(update_data)
    
    save_settings(settings)
    return {"status": "success", "settings": settings}

@app.get("/metrics")
def get_metrics():
    """Exposes Prometheus compliant metrics format."""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

@app.post("/v1/infer")
async def infer_v1(request: schemas.InferRequest, db: Session = Depends(get_db)):
    """
    Standardized inference API endpoint.
    Translates cost_sensitivity (0.0 to 1.0) into routing preference settings.
    """
    if request.cost_sensitivity is not None:
        if request.cost_sensitivity >= 0.7:
            pref = "cost"
        elif request.cost_sensitivity <= 0.3:
            pref = "quality"
        else:
            pref = "balanced"
    else:
        pref = "balanced"

    route_req = schemas.RouteRequest(
        prompt=request.prompt,
        optimization_preference=pref,
        history=request.history,
        use_cache=request.use_cache
    )
    return await route_query(route_req, db)

@app.post("/v1/chat/completions")
async def openai_chat_completions(
    request: schemas.OpenAIChatRequest,
    db: Session = Depends(get_db)
):
    import time
    import uuid
    
    if not request.messages:
        raise HTTPException(status_code=400, detail="Messages list cannot be empty")
        
    last_msg = request.messages[-1]
    prompt = last_msg.content
    
    # Map messages to ChatMessage history
    history = []
    for msg in request.messages[:-1]:
        history.append(schemas.ChatMessage(role=msg.role, content=msg.content))
        
    # Autocomplete/FIM detection heuristics
    is_autocomplete = False
    fim_indicators = [
        "<fim_prefix>",
        "<fim_suffix>",
        "<fim_middle>",
        "<|fim_prefix|>",
        "<|fim_suffix|>",
        "<|fim_middle|>",
        "// path:",
        "# path:",
        "<pre>",
        "<suff>",
        "// prefix",
        "// suffix"
    ]
    if any(ind in prompt for ind in fim_indicators):
        is_autocomplete = True
        
    # Auto-select latency preference for autocomplete, otherwise balanced
    pref = "latency" if is_autocomplete else "balanced"
    
    settings = load_settings()
    ollama_client = OllamaClient(
        model=settings.get("local_model") or os.getenv("LOCAL_MODEL_NAME", "gemma4:e2b")
    )
    cloud_client = CloudClient(
        fireworks_key=settings.get("fireworks_api_key"),
        openai_key=settings.get("openai_api_key"),
        fireworks_model=settings.get("fireworks_model"),
        openai_model=settings.get("openai_model")
    )
    router = RouterAgent(
        ollama_client=ollama_client,
        cloud_client=cloud_client,
        confidence_threshold=settings.get("confidence_threshold", 0.5),
        privacy_threshold=settings.get("privacy_threshold", "warning")
    )

    
    # Convert ChatMessage objects to raw dicts for history
    history_list = [{"role": h.role, "content": h.content} for h in history]
    
    chat_id = f"chatcmpl-{uuid.uuid4().hex}"
    created_time = int(time.time())
    
    if request.stream:
        async def stream_generator():
            meta = None
            full_text = ""
            final_summary = None
            
            try:
                async for chunk in router.route_and_execute(
                    prompt=prompt,
                    preference=pref,
                    use_cache=True,
                    history=history_list,
                    db=db
                ):
                    if chunk["type"] == "meta":
                        meta = chunk
                    elif chunk["type"] == "content":
                        text = chunk["text"]
                        full_text += text
                        payload = {
                            "id": chat_id,
                            "object": "chat.completion.chunk",
                            "created": created_time,
                            "model": "inferflow-router",
                            "choices": [
                                {
                                    "index": 0,
                                    "delta": {"content": text},
                                    "finish_reason": None
                                }
                            ]
                        }
                        yield f"data: {json.dumps(payload)}\n\n"
                    elif chunk["type"] == "final":
                        final_summary = chunk
                        
                        log_id = None
                        if meta:
                            try:
                                from analyzers.cost_estimator import CostEstimator
                                cost_est = CostEstimator.estimate_costs(prompt, meta.get("complexity", "medium"), "general")
                                est_cloud_cost = cost_est["cloud"]["total_cost"]
                                
                                log = models.RoutingLog(
                                    prompt=prompt,
                                    response=final_summary.get("full_response", ""),
                                    routing_path=meta.get("routing_path", "local"),
                                    routing_reason=meta.get("routing_reason", ""),
                                    privacy_level=meta.get("privacy_level", "safe"),
                                    complexity=meta.get("complexity", "medium"),
                                    confidence=meta.get("confidence", 0.5),
                                    prompt_tokens=final_summary.get("prompt_tokens", 0),
                                    completion_tokens=final_summary.get("completion_tokens", 0),
                                    estimated_cost=est_cloud_cost,
                                    actual_cost=final_summary.get("actual_cost", 0.0),
                                    estimated_latency=meta.get("estimated_latency", 0.0),
                                    actual_latency=final_summary.get("actual_latency", 0.0),
                                    cpu_utilization=final_summary.get("cpu_utilization", 0.0),
                                    memory_utilization=final_summary.get("memory_utilization", 0.0)
                                )
                                db.add(log)
                                db.commit()
                                db.refresh(log)
                                log_id = log.id
                                
                                # Update Prometheus Metrics
                                routing_counter.labels(path=meta.get("routing_path", "local")).inc()
                                cost_saved_req = max(0.0, est_cloud_cost - final_summary.get("actual_cost", 0.0))
                                if cost_saved_req > 0:
                                    cost_saved_counter.inc(cost_saved_req)
                                    
                                if meta.get("routing_path") in ["local", "cache"]:
                                    tokens_saved_req = log.prompt_tokens + log.completion_tokens
                                    tokens_saved_counter.inc(tokens_saved_req)
                                    
                                latency_histogram.observe(final_summary.get("actual_latency", 0.0))
                                
                                # Set cache
                                if meta.get("routing_path") in ["local", "cloud"]:
                                    cache = SemanticCache(ollama_client)
                                    await cache.set(prompt, final_summary.get("full_response", ""), db)
                            except Exception as ex:
                                print(f"Error saving log during OpenAI stream: {ex}")
                                
                        # Final stop chunk
                        final_payload = {
                            "id": chat_id,
                            "object": "chat.completion.chunk",
                            "created": created_time,
                            "model": "inferflow-router",
                            "choices": [
                                {
                                    "index": 0,
                                    "delta": {},
                                    "finish_reason": "stop"
                                }
                            ]
                        }
                        yield f"data: {json.dumps(final_payload)}\n\n"
                        yield "data: [DONE]\n\n"
            except Exception as e:
                err_payload = {
                    "error": {
                        "message": str(e),
                        "type": "server_error",
                        "code": None
                    }
                }
                yield f"data: {json.dumps(err_payload)}\n\n"
                
        return StreamingResponse(stream_generator(), media_type="text/event-stream")
    else:
        meta = None
        full_text = ""
        final_summary = None
        try:
            async for chunk in router.route_and_execute(
                prompt=prompt,
                preference=pref,
                use_cache=True,
                history=history_list,
                db=db
            ):
                if chunk["type"] == "meta":
                    meta = chunk
                elif chunk["type"] == "content":
                    full_text += chunk["text"]
                elif chunk["type"] == "final":
                    final_summary = chunk
                    
            if meta and final_summary:
                try:
                    from analyzers.cost_estimator import CostEstimator
                    cost_est = CostEstimator.estimate_costs(prompt, meta.get("complexity", "medium"), "general")
                    est_cloud_cost = cost_est["cloud"]["total_cost"]
                    
                    log = models.RoutingLog(
                        prompt=prompt,
                        response=final_summary.get("full_response", ""),
                        routing_path=meta.get("routing_path", "local"),
                        routing_reason=meta.get("routing_reason", ""),
                        privacy_level=meta.get("privacy_level", "safe"),
                        complexity=meta.get("complexity", "medium"),
                        confidence=meta.get("confidence", 0.5),
                        prompt_tokens=final_summary.get("prompt_tokens", 0),
                        completion_tokens=final_summary.get("completion_tokens", 0),
                        estimated_cost=est_cloud_cost,
                        actual_cost=final_summary.get("actual_cost", 0.0),
                        estimated_latency=meta.get("estimated_latency", 0.0),
                        actual_latency=final_summary.get("actual_latency", 0.0),
                        cpu_utilization=final_summary.get("cpu_utilization", 0.0),
                        memory_utilization=final_summary.get("memory_utilization", 0.0)
                    )
                    db.add(log)
                    db.commit()
                    db.refresh(log)
                    
                    routing_counter.labels(path=meta.get("routing_path", "local")).inc()
                    cost_saved_req = max(0.0, est_cloud_cost - final_summary.get("actual_cost", 0.0))
                    if cost_saved_req > 0:
                        cost_saved_counter.inc(cost_saved_req)
                        
                    if meta.get("routing_path") in ["local", "cache"]:
                        tokens_saved_req = log.prompt_tokens + log.completion_tokens
                        tokens_saved_counter.inc(tokens_saved_req)
                        
                    latency_histogram.observe(final_summary.get("actual_latency", 0.0))
                    
                    if meta.get("routing_path") in ["local", "cloud"]:
                        cache = SemanticCache(ollama_client)
                        await cache.set(prompt, final_summary.get("full_response", ""), db)
                except Exception as ex:
                    print(f"Error saving log during non-stream: {ex}")
                    
            return {
                "id": chat_id,
                "object": "chat.completion",
                "created": created_time,
                "model": "inferflow-router",
                "choices": [
                    {
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": full_text
                        },
                        "finish_reason": "stop"
                    }
                ],
                "usage": {
                    "prompt_tokens": final_summary.get("prompt_tokens", 0) if final_summary else 0,
                    "completion_tokens": final_summary.get("completion_tokens", 0) if final_summary else 0,
                    "total_tokens": (final_summary.get("prompt_tokens", 0) + final_summary.get("completion_tokens", 0)) if final_summary else 0
                }
            }
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/benchmark/replay")

def run_benchmark_replay(request: schemas.SettingsUpdateRequest, db: Session = Depends(get_db)):
    """
    Runs an offline simulation replay on historical routing logs in SQLite,
    projecting performance/costs under alternate routing policies.
    """
    settings = load_settings()
    conf_threshold = request.confidence_threshold if request.confidence_threshold is not None else settings.get("confidence_threshold", 0.5)
    cost_w = request.cost_weight if request.cost_weight is not None else settings.get("cost_weight", 0.4)
    latency_w = request.latency_weight if request.latency_weight is not None else settings.get("latency_weight", 0.3)
    quality_w = request.quality_weight if request.quality_weight is not None else settings.get("quality_weight", 0.3)
    priv_threshold = request.privacy_threshold if request.privacy_threshold is not None else settings.get("privacy_threshold", "warning")

    if cost_w >= 0.6:
        pref = "cost"
    elif latency_w >= 0.6:
        pref = "latency"
    elif quality_w >= 0.6:
        pref = "quality"
    else:
        pref = "balanced"

    logs = db.query(models.RoutingLog).order_by(models.RoutingLog.timestamp.desc()).limit(100).all()
    total_logs = len(logs)
    
    if total_logs == 0:
        return {
            "status": "success",
            "total_simulated": 0,
            "results": []
        }

    policies = [
        {"name": "Actual Run History", "pref": "actual", "conf_thresh": 0.5},
        {"name": "Balanced (Simulated)", "pref": "balanced", "conf_thresh": 0.5},
        {"name": "Cost-Saver (Simulated)", "pref": "cost", "conf_thresh": 0.75},
        {"name": "Latency-Saver (Simulated)", "pref": "latency", "conf_thresh": 0.25},
    ]

    results = []
    for policy in policies:
        sim_pref = policy["pref"]
        sim_thresh = policy["conf_thresh"]
        
        sim_cost = 0.0
        sim_latency = 0.0
        sim_tokens_saved = 0
        path_counts = {"local": 0, "cloud": 0, "hybrid": 0, "cache": 0}

        for log in logs:
            if sim_pref == "actual":
                sim_cost += log.actual_cost
                sim_latency += log.actual_latency
                if log.routing_path in ["local", "cache"]:
                    sim_tokens_saved += (log.prompt_tokens + log.completion_tokens)
                path_counts[log.routing_path] = path_counts.get(log.routing_path, 0) + 1
                continue

            sim_path = "local"
            if log.routing_path == "cache":
                sim_path = "cache"
            elif log.privacy_level == "critical":
                sim_path = "local"
            else:
                complexity_vals = {"simple": 0.1, "medium": 0.5, "high": 0.9}
                comp_val = complexity_vals.get(log.complexity, 0.5)
                escalate_score = (1.0 - log.confidence) * 0.6 + comp_val * 0.4
                
                if sim_pref == "cost":
                    escalate_score -= 0.25
                elif sim_pref == "quality":
                    escalate_score += 0.25
                elif sim_pref == "latency":
                    if log.complexity == "simple":
                        escalate_score -= 0.15
                    elif log.complexity == "high":
                        escalate_score += 0.15

                is_hybrid_trigger = (log.prompt_tokens > 250) and log.complexity == "high"
                if is_hybrid_trigger and sim_pref != "cost":
                    sim_path = "hybrid"
                elif escalate_score >= sim_thresh:
                    if log.privacy_level == "warning" and priv_threshold == "warning":
                        sim_path = "local"
                    else:
                        sim_path = "cloud"
                else:
                    sim_path = "local"

            path_counts[sim_path] += 1

            if sim_path == "cache":
                sim_cost += 0.0
                sim_latency += 0.05
                sim_tokens_saved += (log.prompt_tokens + log.completion_tokens)
            elif sim_path == "local":
                sim_cost += 0.0
                if log.routing_path in ["local", "cache"]:
                    sim_latency += log.actual_latency
                else:
                    sim_latency += max(0.1, log.completion_tokens * 0.04)
                sim_tokens_saved += (log.prompt_tokens + log.completion_tokens)
            elif sim_path == "cloud":
                sim_cost += log.estimated_cost
                if log.routing_path in ["cloud", "hybrid"]:
                    sim_latency += log.actual_latency
                else:
                    sim_latency += 0.5 + log.completion_tokens * 0.015
            elif sim_path == "hybrid":
                sim_cost += (log.prompt_tokens * 0.3 * 1.0 + log.completion_tokens * 3.0) / 1_000_000.0
                if log.routing_path == "hybrid":
                    sim_latency += log.actual_latency
                else:
                    sim_latency += (log.prompt_tokens * 0.02) + (0.5 + log.completion_tokens * 0.015)

        results.append({
            "policy_name": policy["name"],
            "preference": sim_pref,
            "total_cost": round(sim_cost, 6),
            "total_latency": round(sim_latency / total_logs, 2),
            "tokens_saved": sim_tokens_saved,
            "path_distribution": path_counts
        })

    return {
        "status": "success",
        "total_simulated": total_logs,
        "results": results
    }
