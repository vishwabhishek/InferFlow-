import json
from typing import Dict, Any
from inference.ollama_client import OllamaClient

class ComplexityAnalyzer:
    def __init__(self, ollama_client: OllamaClient):
        self.ollama = ollama_client

    async def analyze(self, prompt: str) -> Dict[str, Any]:
        """Analyzes prompt cognitive complexity using local Gemma 4."""
        system_prompt = (
            "You are a Cognitive Task Complexity Analyzer.\n"
            "Evaluate the user's prompt and determine its reasoning complexity level ('simple', 'medium', or 'high') and category ('coding', 'math', 'creative', 'reasoning', 'translation', 'general').\n"
            "Criteria:\n"
            "- simple: Quick fact retrieval, basic formatting, casual conversational queries, or short translations.\n"
            "- medium: Standard coding tasks, structured explanations, summaries under 5 pages, creative drafts.\n"
            "- high: Multi-document synthesis, complex software architecture/debugging, advanced logic/math proofs, or highly nuanced reasoning.\n\n"
            "Respond ONLY in valid JSON format with keys 'complexity', 'category', and 'reason'. Do not output markdown backticks or any surrounding text."
        )

        user_input = f"Analyze this prompt:\n\"\"\"\n{prompt}\n\"\"\""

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
            return {
                "complexity": result.get("complexity", "medium"),
                "category": result.get("category", "general"),
                "reason": result.get("reason", "Task evaluated for moderate reasoning capacity.")
            }
        except Exception as e:
            print(f"ComplexityAnalyzer error: {e}")
            # Intelligent fallback based on prompt length or keywords
            prompt_len = len(prompt.split())
            if prompt_len < 10:
                return {"complexity": "simple", "category": "general", "reason": "Short prompt, defaulting to simple."}
            elif "code" in prompt.lower() or "function" in prompt.lower() or "class" in prompt.lower():
                return {"complexity": "medium", "category": "coding", "reason": "Coding keyword matched, defaulting to medium coding."}
            return {"complexity": "medium", "category": "general", "reason": "Defaulting to medium complexity."}
