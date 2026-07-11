import re
import json
from typing import Dict, Any
from inference.ollama_client import OllamaClient

# Common regex patterns for PII
EMAIL_REGEX = re.compile(r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+')
# Standard API keys / secrets (matches common high-entropy structures like gpt/sk- or raw hex)
API_KEY_REGEX = re.compile(r'(?:api_key|apikey|secret|passwd|password|private_key|token)[\s:=\'"]+([a-zA-Z0-9\-_]{16,64})', re.IGNORECASE)
CREDIT_CARD_REGEX = re.compile(r'\b(?:\d[ -]*?){13,16}\b')
SSN_REGEX = re.compile(r'\b\d{3}-\d{2}-\d{4}\b')

class PrivacyAnalyzer:
    def __init__(self, ollama_client: OllamaClient):
        self.ollama = ollama_client

    async def analyze(self, prompt: str) -> Dict[str, Any]:
        """Analyzes prompt for privacy risks using heuristics + local Gemma 4."""
        # 1. Check quick regex patterns
        heuristics_matches = []
        if EMAIL_REGEX.search(prompt):
            heuristics_matches.append("Email address detected")
        if API_KEY_REGEX.search(prompt):
            heuristics_matches.append("Possible credential/API key detected")
        if CREDIT_CARD_REGEX.search(prompt):
            heuristics_matches.append("Possible credit card number detected")
        if SSN_REGEX.search(prompt):
            heuristics_matches.append("Social Security Number detected")

        # If high-risk heuristics match, immediately return CRITICAL without calling Gemma
        if len(heuristics_matches) >= 2 or any("credential" in m or "credit card" in m for m in heuristics_matches):
            return {
                "privacy_level": "critical",
                "reason": f"Heuristic scan triggered: {', '.join(heuristics_matches)}"
            }

        # 2. Query local Gemma 4 for semantic privacy detection (e.g. medical, trade secrets, sensitive financial)
        system_prompt = (
            "You are a strict Privacy and PII Analysis Agent.\n"
            "Analyze the user's prompt for sensitive data, including:\n"
            "- Personally Identifiable Information (names combined with addresses, emails, SSNs, phone numbers)\n"
            "- Credentials (passwords, private keys, API tokens)\n"
            "- Health/Medical records\n"
            "- Financial transactions, account numbers, or balances\n"
            "- Proprietary corporate documents or trade secrets\n\n"
            "Respond ONLY in valid JSON format, with keys 'privacy_level' (either 'safe', 'warning', or 'critical') "
            "and 'reason' (a brief explanation of your decision). Do not output any markdown formatting, backticks, or extra text."
        )

        user_input = f"Analyze this prompt:\n\"\"\"\n{prompt}\n\"\"\""

        try:
            raw_response = await self.ollama.generate(
                prompt=user_input,
                system_prompt=system_prompt,
                temperature=0.0
            )
            
            # Clean response from backticks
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
            
            # If heuristics found a mild match (like a single email) but Gemma said safe, upgrade it to warning
            if heuristics_matches and result.get("privacy_level") == "safe":
                result["privacy_level"] = "warning"
                result["reason"] = f"{result['reason']} (Heuristics also found: {', '.join(heuristics_matches)})"

            return {
                "privacy_level": result.get("privacy_level", "safe"),
                "reason": result.get("reason", "No sensitive information detected.")
            }
        except Exception as e:
            # Fallback if Ollama fails or Gemma returns malformed JSON
            print(f"PrivacyAnalyzer error: {e}")
            if heuristics_matches:
                return {
                    "privacy_level": "warning",
                    "reason": f"Heuristics detected: {', '.join(heuristics_matches)}. (Gemma check failed)"
                }
            return {
                "privacy_level": "safe",
                "reason": "Unable to run semantic privacy check. Defaulting to safe."
            }
