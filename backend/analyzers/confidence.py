import json
from typing import Dict, Any
from inference.ollama_client import OllamaClient

class ConfidenceClassifier:
    def __init__(self, ollama_client: OllamaClient):
        self.ollama = ollama_client

    async def analyze(self, prompt: str) -> Dict[str, Any]:
        """Queries local Gemma 4 to evaluate its own confidence in answering the prompt (0.0 to 1.0)."""
        system_prompt = (
            "You are a Self-Confidence Evaluation Agent for an LLM.\n"
            "Given the user's prompt, estimate your confidence in answering it accurately and comprehensively, "
            "taking into account typical local model constraints (e.g. smaller parameter size, no real-time internet search, limited reasoning steps).\n"
            "Provide a score between 0.0 (cannot answer, requires heavy reasoning/cloud model, high hallucination risk) "
            "and 1.0 (extremely simple, standard factual knowledge, or simple formatting).\n\n"
            "Respond ONLY in valid JSON format with keys 'confidence' (float) and 'reason' (string). "
            "Do not output markdown backticks, code blocks, or extra text."
        )

        user_input = f"Evaluate your confidence for this prompt:\n\"\"\"\n{prompt}\n\"\"\""

        try:
            raw_response = await self.ollama.generate(
                prompt=user_input,
                system_prompt=system_prompt,
                temperature=0.0
            )

            cleaned = raw_response.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("```")[1]
                if cleaned.startswith("json"):
                    cleaned = cleaned[4:]
                cleaned = cleaned.strip()
                if cleaned.endswith("```"):
                    cleaned = cleaned[:-3]
                cleaned = cleaned.strip()

            result = json.loads(cleaned)
            confidence = float(result.get("confidence", 0.5))
            # Bound confidence between 0.0 and 1.0
            confidence = max(0.0, min(1.0, confidence))

            return {
                "confidence": confidence,
                "reason": result.get("reason", "Evaluated self-confidence for serving locally.")
            }
        except Exception as e:
            print(f"ConfidenceClassifier error: {e}")
            # Dynamic fallback: lower confidence for programming/math keywords
            prompt_lower = prompt.lower()
            if any(w in prompt_lower for w in ["prove", "theorem", "quantum", "optimize", "architect"]):
                return {"confidence": 0.3, "reason": "Complex keywords matched. Fallback confidence set to 0.3."}
            return {"confidence": 0.6, "reason": "Defaulting to moderate confidence."}
