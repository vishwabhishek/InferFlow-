import asyncio
import time
import psutil
from typing import Dict, Any, Tuple, AsyncGenerator, List
from sqlalchemy.orm import Session

from inference.ollama_client import OllamaClient
from inference.cloud_client import CloudClient
from analyzers.privacy import PrivacyAnalyzer
from analyzers.complexity import ComplexityAnalyzer
from analyzers.cost_estimator import CostEstimator
from analyzers.confidence import ConfidenceClassifier
from analyzers.cache import SemanticCache

class RouterAgent:
    def __init__(
        self,
        ollama_client: OllamaClient,
        cloud_client: CloudClient,
        confidence_threshold: float = 0.5,
        privacy_threshold: str = "warning"  # warning or critical to force local
    ):
        self.ollama = ollama_client
        self.cloud = cloud_client
        self.privacy_analyzer = PrivacyAnalyzer(ollama_client)
        self.complexity_analyzer = ComplexityAnalyzer(ollama_client)
        self.confidence_classifier = ConfidenceClassifier(ollama_client)
        self.semantic_cache = SemanticCache(ollama_client)
        
        # Thresholds
        self.confidence_threshold = confidence_threshold
        self.privacy_threshold = privacy_threshold

    def _get_system_metrics(self) -> Tuple[float, float]:
        """Reads CPU and Memory utilization on the host machine."""
        try:
            cpu = psutil.cpu_percent(interval=None)
            memory = psutil.virtual_memory().percent
            return cpu, memory
        except Exception:
            return 0.0, 0.0

    async def route_and_execute(
        self,
        prompt: str,
        preference: str,
        use_cache: bool,
        history: List[Dict[str, str]],
        db: Session
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Main entrypoint. Analyzes the prompt, determines the path, 
        and yields execution details + streamed tokens.
        """
        start_time = time.time()
        cpu_start, mem_start = self._get_system_metrics()

        # Autocomplete/FIM Fast-Path detection heuristics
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

        if is_autocomplete:
            yield {
                "type": "meta",
                "routing_path": "local",
                "routing_reason": "Autocomplete Fast-Path Bypass: Bypassed routing analysis to minimize keystroke latency.",
                "privacy_level": "safe",
                "complexity": "simple",
                "confidence": 1.0,
                "prompt_tokens": CostEstimator.estimate_tokens(prompt),
                "completion_tokens": 15,
                "estimated_cost": 0.0,
                "actual_cost": 0.0,
                "actual_latency": 0.0,
                "cpu_utilization": cpu_start,
                "memory_utilization": mem_start
            }
            full_response = ""
            formatted_messages = [{"role": "user", "content": prompt}]
            async for chunk in self.ollama.chat_stream(formatted_messages):
                full_response += chunk
                yield {"type": "content", "text": chunk}
                
            actual_latency = time.time() - start_time
            cpu_end, mem_end = self._get_system_metrics()
            completion_tokens = CostEstimator.estimate_tokens(full_response)
            yield {
                "type": "final",
                "full_response": full_response,
                "prompt_tokens": CostEstimator.estimate_tokens(prompt),
                "completion_tokens": completion_tokens,
                "actual_cost": 0.0,
                "actual_latency": actual_latency,
                "cpu_utilization": (cpu_start + cpu_end) / 2,
                "memory_utilization": (mem_start + mem_end) / 2
            }
            return

        # 1. Semantic Cache Check (if enabled)
        if use_cache:
            cache_hit = await self.semantic_cache.get(prompt, db)
            if cache_hit:
                cached_resp, similarity = cache_hit
                latency = time.time() - start_time
                cpu_end, mem_end = self._get_system_metrics()
                
                # Yield Cache metadata
                yield {
                    "type": "meta",
                    "routing_path": "cache",
                    "routing_reason": f"Semantic Cache Hit (similarity: {similarity:.2f})",
                    "privacy_level": "safe",
                    "complexity": "simple",
                    "confidence": 1.0,
                    "prompt_tokens": CostEstimator.estimate_tokens(prompt),
                    "completion_tokens": CostEstimator.estimate_tokens(cached_resp),
                    "actual_cost": 0.0,
                    "actual_latency": latency,
                    "cpu_utilization": (cpu_start + cpu_end) / 2,
                    "memory_utilization": (mem_start + mem_end) / 2,
                    "model_name": "Semantic Cache"
                }
                
                # Stream cached content
                # Split response into words to simulate streaming
                words = cached_resp.split(" ")
                for i in range(0, len(words), 3):
                    chunk = " ".join(words[i:i+3]) + " "
                    yield {"type": "content", "text": chunk}
                    await asyncio.sleep(0.01)
                return

        # Check for direct route bypass modes
        if preference in ("force_cloud", "force_local", "force_hybrid"):
            privacy_level = "safe"
            complexity = "high" if preference == "force_hybrid" else "medium"
            category = "general"
            confidence = 1.0
            prompt_tokens = CostEstimator.estimate_tokens(prompt)
            est_completion_tokens = 250
            est_cloud_cost = CostEstimator.estimate_costs(prompt, complexity, category)["cloud"]["total_cost"]
            
            if preference == "force_cloud":
                routing_path = "cloud"
            elif preference == "force_local":
                routing_path = "local"
            else:
                routing_path = "hybrid"
            reason = f"Direct Route Bypass: Forced {routing_path} execution."
        else:
            # 2. Run analyzers in parallel
            privacy_task = self.privacy_analyzer.analyze(prompt)
            complexity_task = self.complexity_analyzer.analyze(prompt)
            confidence_task = self.confidence_classifier.analyze(prompt)

            privacy_res, complexity_res, confidence_res = await asyncio.gather(
                privacy_task, complexity_task, confidence_task
            )

            privacy_level = privacy_res["privacy_level"]
            complexity = complexity_res["complexity"]
            category = complexity_res["category"]
            confidence = confidence_res["confidence"]

            # Calculate estimated cost
            cost_estimation = CostEstimator.estimate_costs(prompt, complexity, category)
            prompt_tokens = cost_estimation["prompt_tokens"]
            est_completion_tokens = cost_estimation["estimated_completion_tokens"]
            est_cloud_cost = cost_estimation["cloud"]["total_cost"]

            # 3. Decision Logic
            routing_path = "local"
            reason = ""

            # Complexity valuation
            complexity_vals = {"simple": 0.1, "medium": 0.5, "high": 0.9}
            comp_val = complexity_vals.get(complexity, 0.5)

            # Base escalation score: low confidence and high complexity increase escalation
            escalate_score = (1.0 - confidence) * 0.6 + comp_val * 0.4

            # Safety override: if critical privacy, force local execution immediately
            if privacy_level == "critical":
                routing_path = "local"
                reason = "Force Local: Critical PII/sensitive data detected in prompt."
            elif preference == "offline":
                routing_path = "local"
                reason = "Force Local: User preference set to Offline-First."
            else:
                # Adjust score based on user optimization preferences
                if preference == "cost":
                    escalate_score -= 0.25  # Lean heavily local
                elif preference == "quality":
                    escalate_score += 0.25  # Lean heavily cloud
                elif preference == "latency":
                    # Local has no network RTT, so favor local for simple/medium
                    if complexity == "simple":
                        escalate_score -= 0.15
                    elif complexity == "high":
                        escalate_score += 0.15

                # Hybrid routing check: long prompt with high complexity
                # For demo, trigger hybrid if prompt is long or requests document analysis
                is_hybrid_trigger = (prompt_tokens > 250 or "summarize" in prompt.lower()) and complexity == "high"

                if is_hybrid_trigger and preference != "cost":
                    routing_path = "hybrid"
                    reason = "Hybrid Pipeline: Long context with high reasoning requirement. Chunking locally first."
                elif escalate_score >= self.confidence_threshold:
                    # If privacy level is warning, we might still want to check if user allows cloud
                    if privacy_level == "warning" and self.privacy_threshold == "warning":
                        routing_path = "local"
                        reason = f"Force Local: Privacy level is 'warning' (PII/sensitive risk), overriding cloud escalation (score: {escalate_score:.2f})."
                    else:
                        routing_path = "cloud"
                        reason = f"Cloud Escalation: Low local confidence ({confidence:.2f}) and high task requirements (score: {escalate_score:.2f})."
                else:
                    routing_path = "local"
                    reason = f"Local Execution: High local confidence ({confidence:.2f}) for task requirements (score: {escalate_score:.2f})."

        # Determine the actual model name based on routing path
        active_model = "Unknown"
        if routing_path == "local":
            active_model = f"Local: {self.ollama.model}"
        elif routing_path == "cloud":
            if self.cloud.fireworks_key:
                active_model = f"Cloud: {self.cloud.fireworks_model.split('/')[-1]}"
            elif self.cloud.openai_key:
                active_model = f"Cloud: {self.cloud.openai_model}"
            else:
                active_model = "Simulated Cloud"
        elif routing_path == "hybrid":
            if self.cloud.fireworks_key:
                active_model = f"Hybrid (Gemma + {self.cloud.fireworks_model.split('/')[-1]})"
            elif self.cloud.openai_key:
                active_model = f"Hybrid (Gemma + {self.cloud.openai_model})"
            else:
                active_model = "Hybrid (Gemma + Cloud)"

        # Yield routing metadata first so frontend can display decision path
        yield {
            "type": "meta",
            "routing_path": routing_path,
            "routing_reason": reason,
            "privacy_level": privacy_level,
            "complexity": complexity,
            "confidence": confidence,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": est_completion_tokens,
            "estimated_cost": est_cloud_cost if routing_path != "local" else 0.0,
            "actual_cost": 0.0,  # Updated at the end
            "actual_latency": 0.0,  # Updated at the end
            "cpu_utilization": cpu_start,
            "memory_utilization": mem_start,
            "model_name": active_model
        }

        # 4. Execution Pipeline
        full_response = ""
        exec_start = time.time()

        # Format history for chat context
        formatted_messages = []
        for msg in history:
            formatted_messages.append({"role": msg["role"], "content": msg["content"]})
        formatted_messages.append({"role": "user", "content": prompt})

        if routing_path == "local":
            # Stream from local Gemma 4
            async for chunk in self.ollama.chat_stream(formatted_messages):
                full_response += chunk
                yield {"type": "content", "text": chunk}

        elif routing_path == "cloud":
            # Stream from remote cloud model
            async for chunk in self.cloud.chat_stream(formatted_messages):
                full_response += chunk
                yield {"type": "content", "text": chunk}

        elif routing_path == "hybrid":
            # 1. Local preprocess/summarization using Gemma 4
            yield {"type": "content", "text": "\n⚡ *[System: Initializing Hybrid Pipeline - Gemma 4 Preprocessing local chunks...]*\n"}
            
            # Simulate chunking the prompt/context
            chunks = [prompt[i:i+300] for i in range(0, len(prompt), 300)]
            if len(chunks) > 3:
                chunks = chunks[:3]  # Cap for safety in demo
            
            summaries = []
            for idx, chunk in enumerate(chunks):
                yield {"type": "content", "text": f"\n*[Gemma 4: Summarizing Chunk {idx+1}/{len(chunks)}...]*\n"}
                chunk_prompt = f"Summarize this document chunk briefly in 2 sentences focusing on key terms:\n{chunk}"
                summary = await self.ollama.generate(chunk_prompt, temperature=0.1)
                summaries.append(summary)
                yield {"type": "content", "text": f"✓ *Summary {idx+1} complete.*\n"}

            # 2. Compile aggregated summary
            combined_summary = "\n".join([f"Chunk {i+1} Summary: {s}" for i, s in enumerate(summaries)])
            yield {"type": "content", "text": "\n☁️ *[System: Forwarding consolidated summaries to cloud for final synthesis...]*\n\n"}
            
            # Send to cloud for final response
            hybrid_messages = [
                {"role": "system", "content": "You are a master synthesis model. Combine the following local document chunk summaries into a single comprehensive final answer."},
                {"role": "user", "content": f"Summaries of document:\n{combined_summary}\n\nOriginal Request: Write a comprehensive synthesis response."}
            ]
            
            async for chunk in self.cloud.chat_stream(hybrid_messages):
                full_response += chunk
                yield {"type": "content", "text": chunk}

        # Calculate actual stats
        actual_latency = time.time() - start_time
        cpu_end, mem_end = self._get_system_metrics()
        
        # Calculate actual completion tokens
        completion_tokens = CostEstimator.estimate_tokens(full_response)
        
        # Compute actual cost (0 for local/cache, cloud rates for cloud/hybrid)
        actual_cost = 0.0
        if routing_path == "cloud":
            actual_cost = (
                (prompt_tokens * 1.0) + 
                (completion_tokens * 3.0)
            ) / 1_000_000.0
        elif routing_path == "hybrid":
            # Hybrid cost = local processing (free) + cloud synthesis cost
            # cloud synthesis input is the summarized context length
            summary_tokens = CostEstimator.estimate_tokens(combined_summary)
            actual_cost = (
                (summary_tokens * 1.0) + 
                (completion_tokens * 3.0)
            ) / 1_000_000.0

        # Yield final execution summary
        yield {
            "type": "final",
            "full_response": full_response,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "actual_cost": actual_cost,
            "actual_latency": actual_latency,
            "cpu_utilization": (cpu_start + cpu_end) / 2,
            "memory_utilization": (mem_start + mem_end) / 2
        }

        # Save to database (in the API handler, we will store the log)
        # We pass it back in the final dict so main.py can save it
