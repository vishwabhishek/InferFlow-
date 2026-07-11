import json
import math
from typing import Optional, Tuple
from sqlalchemy.orm import Session
from models import CacheEntry
from inference.ollama_client import OllamaClient

DEFAULT_SIMILARITY_THRESHOLD = 0.88

def cosine_similarity(v1, v2) -> float:
    """Calculates the cosine similarity between two vector lists."""
    if not v1 or not v2 or len(v1) != len(v2):
        return 0.0
    dot_product = sum(x * y for x, y in zip(v1, v2))
    sum1 = sum(x * x for x in v1)
    sum2 = sum(y * y for y in v2)
    denominator = math.sqrt(sum1) * math.sqrt(sum2)
    if not denominator:
        return 0.0
    return dot_product / denominator

class SemanticCache:
    def __init__(self, ollama_client: OllamaClient, similarity_threshold: float = DEFAULT_SIMILARITY_THRESHOLD):
        self.ollama = ollama_client
        self.threshold = similarity_threshold

    async def get(self, prompt: str, db: Session) -> Optional[Tuple[str, float]]:
        """
        Retrieves cached response if a semantically similar prompt exists.
        Returns a tuple of (cached_response, similarity_score) or None.
        """
        # 1. Generate embedding for current prompt
        embedding = await self.ollama.get_embedding(prompt)
        if not embedding or all(val == 0.0 for val in embedding):
            return None

        # 2. Retrieve all cache entries
        # Optimizing: we can filter entries by length if needed, but for our scale, check all
        entries = db.query(CacheEntry).all()
        
        best_match = None
        best_score = -1.0

        for entry in entries:
            try:
                cached_vector = json.loads(entry.embedding)
                similarity = cosine_similarity(embedding, cached_vector)
                if similarity > best_score:
                    best_score = similarity
                    best_match = entry
            except Exception as e:
                print(f"Error parsing cache entry {entry.id}: {e}")
                continue

        if best_match and best_score >= self.threshold:
            print(f"Semantic Cache Hit! Similarity: {best_score:.4f} with prompt ID: {best_match.id}")
            return best_match.response, best_score

        return None

    async def set(self, prompt: str, response: str, db: Session) -> None:
        """Stores a prompt-response pair with its embedding vector in the database."""
        embedding = await self.ollama.get_embedding(prompt)
        if not embedding or all(val == 0.0 for val in embedding):
            return

        # Check if identical prompt exists to avoid duplicate entries
        existing = db.query(CacheEntry).filter(CacheEntry.prompt == prompt).first()
        if existing:
            existing.response = response
            db.commit()
            return

        new_entry = CacheEntry(
            prompt=prompt,
            response=response,
            embedding=json.dumps(embedding),
            prompt_length=len(prompt)
        )
        db.add(new_entry)
        db.commit()
