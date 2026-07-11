from typing import Dict, Any

# Commercial cloud model API pricing per 1,000,000 tokens (e.g. Claude / GPT-4 level)
# Default: Input = $1.00 / million, Output = $3.00 / million
CLOUD_INPUT_COST_PER_M = 1.00
CLOUD_OUTPUT_COST_PER_M = 3.00

# Local model pricing: Free (zero commercial token cost)
LOCAL_INPUT_COST_PER_M = 0.0
LOCAL_OUTPUT_COST_PER_M = 0.0

class CostEstimator:
    @staticmethod
    def estimate_tokens(text: str) -> int:
        """Approximates token count based on character and word count heuristics."""
        if not text:
            return 0
        char_count = len(text)
        word_count = len(text.split())
        # Standard heuristic: 1 token is ~4 characters or ~0.75 words.
        token_estimate = max(1, int((char_count / 4.0 + word_count * 1.3) / 2))
        return token_estimate

    @classmethod
    def estimate_costs(
        cls,
        prompt: str,
        complexity: str,
        category: str,
        cloud_in: float = CLOUD_INPUT_COST_PER_M,
        cloud_out: float = CLOUD_OUTPUT_COST_PER_M
    ) -> Dict[str, Any]:
        """Estimates input/output token usage and dollar costs for local vs cloud."""
        prompt_tokens = cls.estimate_tokens(prompt)

        # Estimate completion length based on complexity and category
        if complexity == "simple":
            completion_tokens = 80
            if category == "translation":
                completion_tokens = int(prompt_tokens * 1.1)
        elif complexity == "medium":
            completion_tokens = 250
            if category == "coding":
                completion_tokens = 350
        else:  # high complexity
            completion_tokens = 600
            if category == "coding":
                completion_tokens = 800
            elif category == "creative":
                completion_tokens = 700

        # Calculate estimated costs
        est_local_cost = (
            (prompt_tokens * LOCAL_INPUT_COST_PER_M) + 
            (completion_tokens * LOCAL_OUTPUT_COST_PER_M)
        ) / 1_000_000.0

        est_cloud_cost = (
            (prompt_tokens * cloud_in) + 
            (completion_tokens * cloud_out)
        ) / 1_000_000.0

        return {
            "prompt_tokens": prompt_tokens,
            "estimated_completion_tokens": completion_tokens,
            "local": {
                "input_cost": (prompt_tokens * LOCAL_INPUT_COST_PER_M) / 1_000_000.0,
                "output_cost": (completion_tokens * LOCAL_OUTPUT_COST_PER_M) / 1_000_000.0,
                "total_cost": est_local_cost
            },
            "cloud": {
                "input_cost": (prompt_tokens * cloud_in) / 1_000_000.0,
                "output_cost": (completion_tokens * cloud_out) / 1_000_000.0,
                "total_cost": est_cloud_cost
            },
            "potential_savings": max(0.0, est_cloud_cost - est_local_cost)
        }
