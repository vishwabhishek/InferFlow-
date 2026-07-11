import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from database import Base

class RoutingLog(Base):
    __tablename__ = "routing_logs"

    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)
    prompt = Column(Text, nullable=False)
    response = Column(Text, nullable=True)
    routing_path = Column(String, nullable=False)  # local, cloud, hybrid, cache
    routing_reason = Column(Text, nullable=True)
    privacy_level = Column(String, nullable=True)  # safe, warning, critical
    complexity = Column(String, nullable=True)     # simple, medium, high
    confidence = Column(Float, nullable=True)
    prompt_tokens = Column(Integer, default=0)
    completion_tokens = Column(Integer, default=0)
    estimated_cost = Column(Float, default=0.0)
    actual_cost = Column(Float, default=0.0)
    estimated_latency = Column(Float, default=0.0)
    actual_latency = Column(Float, default=0.0)
    cpu_utilization = Column(Float, default=0.0)
    memory_utilization = Column(Float, default=0.0)
    rating = Column(Integer, nullable=True)  # 1 = positive, 0 or -1 = negative
    feedback_text = Column(Text, nullable=True)

    feedbacks = relationship("FeedbackLog", back_populates="log", cascade="all, delete-orphan")


class CacheEntry(Base):
    __tablename__ = "cache_entries"

    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)
    prompt = Column(Text, nullable=False)
    response = Column(Text, nullable=False)
    embedding = Column(Text, nullable=False)  # Stored as JSON string of float list
    prompt_length = Column(Integer, nullable=False)


class FeedbackLog(Base):
    __tablename__ = "feedback_logs"

    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)
    log_id = Column(Integer, ForeignKey("routing_logs.id"), nullable=False)
    rating = Column(Integer, nullable=False)  # 1 = thumbs up, 0 = thumbs down
    feedback_text = Column(Text, nullable=True)

    log = relationship("RoutingLog", back_populates="feedbacks")
