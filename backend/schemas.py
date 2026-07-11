from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime

class ChatMessage(BaseModel):
    role: str  # user, assistant, system
    content: str

class RouteRequest(BaseModel):
    prompt: str
    optimization_preference: str = "balanced"  # balanced, cost, latency, quality, offline
    history: Optional[List[ChatMessage]] = []
    use_cache: bool = True

class RouteResponse(BaseModel):
    id: int
    timestamp: datetime
    prompt: str
    response: Optional[str] = None
    routing_path: str
    routing_reason: Optional[str] = None
    privacy_level: Optional[str] = None
    complexity: Optional[str] = None
    confidence: Optional[float] = None
    prompt_tokens: int
    completion_tokens: int
    estimated_cost: float
    actual_cost: float
    estimated_latency: float
    actual_latency: float
    cpu_utilization: float
    memory_utilization: float
    rating: Optional[int] = None
    feedback_text: Optional[str] = None

    class Config:
        from_attributes = True

class FeedbackRequest(BaseModel):
    log_id: int
    rating: int = Field(..., ge=0, le=1)  # 1 = positive (thumbs up), 0 = negative (thumbs down)
    feedback_text: Optional[str] = None

class FeedbackResponse(BaseModel):
    status: str
    message: str

class PathDistribution(BaseModel):
    local: int
    cloud: int
    hybrid: int
    cache: int

class StatsResponse(BaseModel):
    total_queries: int
    path_distribution: PathDistribution
    total_tokens: int
    tokens_saved: int
    total_cost: float
    cost_saved: float
    avg_latency: float
    avg_local_latency: float
    avg_cloud_latency: float
    cpu_utilization: float
    memory_utilization: float

class SettingsUpdateRequest(BaseModel):
    fireworks_api_key: Optional[str] = None
    openai_api_key: Optional[str] = None
    confidence_threshold: Optional[float] = None
    cost_weight: Optional[float] = None
    latency_weight: Optional[float] = None
    quality_weight: Optional[float] = None
    privacy_threshold: Optional[str] = None  # safe, warning, critical

class InferRequest(BaseModel):
    prompt: str
    user_metadata: Optional[Dict[str, Any]] = None
    privacy_flags: Optional[List[str]] = None
    cost_sensitivity: Optional[float] = 0.5  # 0.0 = low cost sensitivity (prefer quality), 1.0 = high cost sensitivity (prefer cheap local)
    history: Optional[List[ChatMessage]] = []
    use_cache: bool = True

class OpenAIMessage(BaseModel):
    role: str
    content: str

class OpenAIChatRequest(BaseModel):
    model: str
    messages: List[OpenAIMessage]
    stream: Optional[bool] = False
    temperature: Optional[float] = 0.7

