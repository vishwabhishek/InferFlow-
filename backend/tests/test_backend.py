import pytest
import json
from unittest.mock import AsyncMock, MagicMock

from analyzers.cost_estimator import CostEstimator
from analyzers.privacy import PrivacyAnalyzer
from analyzers.cache import SemanticCache, cosine_similarity
from analyzers.complexity import ComplexityAnalyzer
from analyzers.confidence import ConfidenceClassifier
from router_agent import RouterAgent
from models import CacheEntry, RoutingLog

def test_cost_estimator_token_approximation():
    # Test short and long strings
    assert CostEstimator.estimate_tokens("") == 0
    assert CostEstimator.estimate_tokens("Hello world") == 2
    
    # 1 token is ~4 chars. "abcdefghijklmnopqrst" (20 chars, 1 word) -> (5 + 1.3)/2 = 3.15 -> 3 tokens
    tokens = CostEstimator.estimate_tokens("abcdefghijklmnopqrst")
    assert tokens >= 1

def test_cost_estimator_pricing():
    # Test simple complexity pricing
    res = CostEstimator.estimate_costs("Translate this sentence.", "simple", "translation")
    assert res["prompt_tokens"] > 0
    assert res["local"]["total_cost"] == 0.0
    assert res["cloud"]["total_cost"] > 0.0
    assert res["potential_savings"] > 0.0

@pytest.mark.asyncio
async def test_privacy_analyzer_heuristics():
    # Initialize mock ollama
    mock_ollama = MagicMock()
    analyzer = PrivacyAnalyzer(mock_ollama)

    # Test credit card heuristic (should trigger CRITICAL immediately without calling Gemma)
    res = await analyzer.analyze("My card number is 4111 1111 1111 1111.")
    assert res["privacy_level"] == "critical"
    assert "Heuristic" in res["reason"]
    mock_ollama.generate.assert_not_called()

    # Test email heuristic (Gemma called, but downgraded/upgraded accordingly)
    mock_ollama.generate = AsyncMock(return_value=json.dumps({
        "privacy_level": "safe",
        "reason": "Clear request."
    }))
    res2 = await analyzer.analyze("Send an email to john@example.com.")
    # Should get warning because heuristic found email even though Gemma returned safe
    assert res2["privacy_level"] == "warning"
    assert "Email address detected" in res2["reason"]

def test_cosine_similarity():
    v1 = [1.0, 0.0, 1.0]
    v2 = [1.0, 0.0, 1.0]
    assert abs(cosine_similarity(v1, v2) - 1.0) < 1e-6

    v3 = [0.0, 1.0, 0.0]
    assert abs(cosine_similarity(v1, v3) - 0.0) < 1e-6

@pytest.mark.asyncio
async def test_semantic_cache_hit_and_miss(db_session):
    # Mock Ollama embedding returns
    mock_ollama = MagicMock()
    mock_ollama.get_embedding = AsyncMock(side_effect=[
        [1.0, 0.5, 0.0],  # Prompt to insert
        [1.0, 0.5, 0.0],  # Search 1 (exact match)
        [0.0, 1.0, 1.0],  # Search 2 (different match)
    ])

    cache = SemanticCache(mock_ollama, similarity_threshold=0.85)

    # Store entry
    await cache.set("How to cook pasta?", "Boil water, add pasta, cook for 8 mins.", db_session)
    
    # Verify DB entry exists
    db_entries = db_session.query(CacheEntry).all()
    assert len(db_entries) == 1
    assert db_entries[0].prompt == "How to cook pasta?"

    # Check exact match cache hit
    hit = await cache.get("How to cook pasta?", db_session)
    assert hit is not None
    assert hit[0] == "Boil water, add pasta, cook for 8 mins."
    assert hit[1] >= 0.99

    # Check different prompt cache miss
    miss = await cache.get("Write code for database.", db_session)
    assert miss is None

@pytest.mark.asyncio
async def test_router_decision_safety_override(db_session):
    mock_ollama = MagicMock()
    mock_cloud = MagicMock()
    
    # Mock analyzers returning critical privacy
    router = RouterAgent(mock_ollama, mock_cloud, confidence_threshold=0.5)
    router.privacy_analyzer.analyze = AsyncMock(return_value={"privacy_level": "critical", "reason": "Secrets found"})
    router.complexity_analyzer.analyze = AsyncMock(return_value={"complexity": "high", "category": "coding", "reason": "Hard code"})
    router.confidence_classifier.analyze = AsyncMock(return_value={"confidence": 0.2, "reason": "Low confidence"})

    # Setup Ollama chat_stream mock
    async def mock_stream(messages):
        yield "Local response"
    router.ollama.chat_stream = mock_stream

    # Route and check results
    generator = router.route_and_execute(
        prompt="Here is my API key sk-12345.",
        preference="quality",  # Even though preference is quality, privacy is critical -> must route local!
        use_cache=False,
        history=[],
        db=db_session
    )

    outputs = []
    async for out in generator:
        outputs.append(out)

    # First output is metadata
    meta = outputs[0]
    assert meta["routing_path"] == "local"
    assert "Force Local" in meta["routing_reason"]

def test_metrics_endpoint(client):
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "inferflow_routing_decisions_total" in response.text

def test_v1_infer_endpoint(client):
    from unittest.mock import patch
    
    async def mock_route_and_execute(*args, **kwargs):
        yield {"type": "meta", "routing_path": "local", "routing_reason": "test"}
        yield {"type": "content", "text": "Hello"}
        yield {"type": "final", "full_response": "Hello", "actual_latency": 0.1, "actual_cost": 0.0}

    with patch("main.RouterAgent.route_and_execute", new=mock_route_and_execute):
        response = client.post("/v1/infer", json={
            "prompt": "Hello standardized router",
            "cost_sensitivity": 0.8,
            "use_cache": False
        })
        assert response.status_code == 200
        assert "text/event-stream" in response.headers["content-type"]


def test_benchmark_replay_endpoint(client, db_session):
    import datetime
    log1 = RoutingLog(
        timestamp=datetime.datetime.utcnow(),
        prompt="Simple math prompt",
        response="Output 4",
        routing_path="local",
        routing_reason="Confidence high",
        privacy_level="safe",
        complexity="simple",
        confidence=0.9,
        prompt_tokens=10,
        completion_tokens=5,
        estimated_cost=0.000015,
        actual_cost=0.0,
        estimated_latency=0.2,
        actual_latency=0.15,
        cpu_utilization=5.0,
        memory_utilization=10.0
    )
    log2 = RoutingLog(
        timestamp=datetime.datetime.utcnow(),
        prompt="Sensitive password",
        response="PII blocked",
        routing_path="local",
        routing_reason="Force local privacy warning",
        privacy_level="warning",
        complexity="medium",
        confidence=0.4,
        prompt_tokens=15,
        completion_tokens=8,
        estimated_cost=0.00003,
        actual_cost=0.0,
        estimated_latency=0.3,
        actual_latency=0.25,
        cpu_utilization=6.0,
        memory_utilization=12.0
    )
    db_session.add(log1)
    db_session.add(log2)
    db_session.commit()

    response = client.post("/api/benchmark/replay", json={})
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["total_simulated"] == 2
    assert len(data["results"]) == 4
    assert data["results"][0]["policy_name"] == "Actual Run History"

def test_openai_compatibility_endpoint(client):
    from unittest.mock import patch
    
    async def mock_route_and_execute(*args, **kwargs):
        yield {"type": "meta", "routing_path": "local", "routing_reason": "test"}
        yield {"type": "content", "text": "Hello"}
        yield {"type": "final", "full_response": "Hello", "actual_latency": 0.1, "actual_cost": 0.0}

    with patch("main.RouterAgent.route_and_execute", new=mock_route_and_execute):
        # 1. Test streaming completions
        response_stream = client.post("/v1/chat/completions", json={
            "model": "inferflow-router",
            "messages": [
                {"role": "user", "content": "Hello compatibility layer"}
            ],
            "stream": True
        })
        assert response_stream.status_code == 200
        assert "text/event-stream" in response_stream.headers["content-type"]
        assert "chat.completion.chunk" in response_stream.text
        assert "Hello" in response_stream.text
        
        # 2. Test non-streaming completions
        response_non_stream = client.post("/v1/chat/completions", json={
            "model": "inferflow-router",
            "messages": [
                {"role": "user", "content": "Hello compatibility layer"}
            ],
            "stream": False
        })
        assert response_non_stream.status_code == 200
        assert "application/json" in response_non_stream.headers["content-type"]
        data = response_non_stream.json()
        assert data["choices"][0]["message"]["content"] == "Hello"
        assert data["model"] == "inferflow-router"


@pytest.mark.asyncio
async def test_router_direct_bypass(db_session):
    mock_ollama = MagicMock()
    mock_cloud = MagicMock()
    
    # In direct bypass, privacy, complexity, and confidence analyzers are not called.
    router = RouterAgent(mock_ollama, mock_cloud, confidence_threshold=0.5)
    
    async def mock_stream(messages):
        yield "Cloud direct response"
    router.cloud.chat_stream = mock_stream

    # Force Cloud Bypass test
    generator = router.route_and_execute(
        prompt="Bypass local completely.",
        preference="force_cloud",
        use_cache=False,
        history=[],
        db=db_session
    )

    outputs = []
    async for out in generator:
        outputs.append(out)

    # First output is metadata and should indicate the routing path is 'cloud'
    meta = outputs[0]
    assert meta["routing_path"] == "cloud"
    assert "Direct Route Bypass" in meta["routing_reason"]
    
    # The analyzers should not have been called at all!
    mock_ollama.generate.assert_not_called()
    mock_ollama.chat.assert_not_called()



