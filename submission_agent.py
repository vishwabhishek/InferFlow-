#!/usr/bin/env python3
import os
import json
import re
import sys
import time
import httpx

# Preload local spaCy model for Named Entity Recognition (Zero-Token Path)
try:
    import spacy
    nlp = spacy.load("en_core_web_sm")
    SPACY_AVAILABLE = True
except Exception as e:
    print(f"Warning: Local spaCy load failed: {e}. Falling back to cloud NER.")
    SPACY_AVAILABLE = False


def get_best_model(allowed_models_str: str) -> str:
    """Parses ALLOWED_MODELS and returns the cheapest/smallest model ID."""
    allowed_models = [m.strip() for m in allowed_models_str.split(",") if m.strip()]
    if not allowed_models:
        raise ValueError("No models found in ALLOWED_MODELS list.")

    # Prioritize 8B or 3B Llama/Gemma models which are extremely token-efficient
    lightweight_patterns = [
        r"8b", r"3b", r"mini", r"light", r"small", r"gemma-2-2b", r"llama-3\.1-8b", r"llama-3\.2-3b"
    ]
    for pattern in lightweight_patterns:
        for model in allowed_models:
            if re.search(pattern, model, re.IGNORECASE):
                print(f"Selecting lightweight model: {model}")
                return model

    # Fallback to the first model in the allowed list
    print(f"Selecting default model: {allowed_models[0]}")
    return allowed_models[0]


def classify_category(prompt: str) -> str:
    """Classifies a prompt into one of the 8 required categories using local rules."""
    prompt_lower = prompt.lower()

    # 1. Named Entity Recognition (NER)
    if any(k in prompt_lower for k in ["extract all named entities", "extract entities", "named entity", "named entities"]):
        return "ner"

    # 2. Sentiment Classification
    if any(k in prompt_lower for k in ["sentiment", "classify the sentiment", "is positive or negative"]):
        return "sentiment"

    # 3. Text Summarization
    if any(k in prompt_lower for k in ["summarize", "summarise", "condense", "summary"]):
        return "summarization"

    # 4. Code Debugging
    if any(k in prompt_lower for k in ["debug", "bug", "find and fix", "correct the implementation", "has a bug"]):
        return "debugging"

    # 5. Code Generation
    if any(k in prompt_lower for k in ["write a function", "write a python", "generate code", "python function that"]):
        return "codegen"

    # 6. Mathematical Reasoning
    if any(k in prompt_lower for k in ["calculate", "how many items", "solve the math", "math problem", "arithmetic", "percentages"]):
        return "math"

    # 7. Logical/Deductive Reasoning
    if any(k in prompt_lower for k in ["puzzle", "logical reasoning", "deductive reasoning", "three friends", "who owns"]):
        return "logic"

    # 8. Factual Knowledge (Default)
    return "factual"


def run_local_ner(prompt: str) -> str:
    """Runs Named Entity Recognition locally using spaCy (Zero-Token Path)."""
    if not SPACY_AVAILABLE:
        raise RuntimeError("spaCy is not loaded.")

    # Standard entities mapping to PERSON, ORG, LOCATION, DATE
    ent_map = {
        "PERSON": "Person",
        "ORG": "Org",
        "GPE": "Location",
        "LOC": "Location",
        "DATE": "Date",
        "TIME": "Date"
    }

    doc = nlp(prompt)
    extracted = []
    seen = set()

    for ent in doc.ents:
        text = ent.text
        label = ent_map.get(ent.label_)
        
        # Rule-based overrides to correct small spaCy model misclassifications
        text_lower = text.lower()
        if any(k in text_lower for k in [" ai", " corp", " inc", " llc", " foundation", " company", " corp"]):
            label = "Org"
            
        if label:
            val = f"{text} ({label})"
            if val not in seen:
                seen.add(val)
                extracted.append(val)

    if not extracted:
        # Fallback to general tokens if standard labels missed but text has capital words
        # (Avoid accuracy gate failure)
        raise ValueError("No matching entities found by spaCy.")

    return ", ".join(extracted)


def get_system_prompt_and_limit(category: str):
    """Returns token-optimized system prompt and max token count for each category."""
    if category == "factual":
        return (
            "You are a factual knowledge assistant. Answer the user's question accurately and concisely.",
            250
        )
    elif category == "math":
        return (
            "You are a mathematical reasoning assistant. Solve the math problem step-by-step and write the final answer clearly at the end in the format: 'Answer: <value>'.",
            350
        )
    elif category == "sentiment":
        return (
            "Classify the sentiment of the text as Positive, Negative, or Neutral, and provide a short one-sentence justification. Format: 'Sentiment: <label>\nJustification: <reason>'.",
            150
        )
    elif category == "summarization":
        return (
            "Summarize the text according to the length constraint. Be extremely concise. Provide only the summary.",
            200
        )
    elif category == "debugging":
        return (
            "Identify the bug in the provided code snippet, explain it in one sentence, and provide the corrected code. Format:\nBug: <explanation>\nCorrected Code:\n```python\n<code>\n```",
            450
        )
    elif category == "logic":
        return (
            "Solve the logical reasoning puzzle step-by-step. Provide the final answer clearly at the end.",
            400
        )
    elif category == "codegen":
        return (
            "Write the requested code function according to the spec. Provide only the code, with no additional explanations.",
            600
        )
    # Default fallback
    return (
        "Respond to the prompt as accurately and concisely as possible.",
        350
    )


def call_fireworks(base_url: str, api_key: str, model: str, system_prompt: str, user_prompt: str, max_tokens: int) -> str:
    """Calls Fireworks AI completions endpoint synchronously."""
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        "temperature": 0.0,
        "max_tokens": max_tokens
    }

    url = f"{base_url.rstrip('/')}/chat/completions"
    
    with httpx.Client(timeout=30.0) as client:
        response = client.post(url, headers=headers, json=payload)
        response.raise_for_status()
        res_json = response.json()
        return res_json["choices"][0]["message"]["content"].strip()


def main():
    print("Starting Track 1 General-Purpose AI Agent...")

    # Load and validate environment variables
    api_key = os.environ.get("FIREWORKS_API_KEY")
    base_url = os.environ.get("FIREWORKS_BASE_URL")
    allowed_models_str = os.environ.get("ALLOWED_MODELS")

    if not api_key or not base_url or not allowed_models_str:
        print("Error: Missing required environment variables.", file=sys.stderr)
        print(f"FIREWORKS_API_KEY present: {bool(api_key)}", file=sys.stderr)
        print(f"FIREWORKS_BASE_URL present: {bool(base_url)}", file=sys.stderr)
        print(f"ALLOWED_MODELS present: {bool(allowed_models_str)}", file=sys.stderr)
        sys.exit(1)

    try:
        model = get_best_model(allowed_models_str)
    except Exception as e:
        print(f"Error selecting model: {e}", file=sys.stderr)
        sys.exit(1)

    # File I/O paths
    input_path = "/input/tasks.json"
    output_path = "/output/results.json"

    # Local testing fallback paths if running outside the container
    if not os.path.exists(input_path):
        input_path = "./input/tasks.json"
        output_path = "./output/results.json"
        # Ensure directories exist locally
        os.makedirs(os.path.dirname(input_path), exist_ok=True)
        os.makedirs(os.path.dirname(output_path), exist_ok=True)

    if not os.path.exists(input_path):
        print(f"Error: Input file not found at {input_path}.", file=sys.stderr)
        sys.exit(1)

    with open(input_path, "r") as f:
        try:
            tasks = json.load(f)
        except Exception as e:
            print(f"Error: Malformed tasks.json: {e}", file=sys.stderr)
            sys.exit(1)

    print(f"Loaded {len(tasks)} tasks to process.")
    results = []

    for idx, task in enumerate(tasks):
        task_id = task.get("task_id")
        prompt = task.get("prompt", "")

        if not task_id:
            print(f"Warning: Task at index {idx} has no task_id. Skipping.")
            continue

        print(f"Processing task {task_id}...")
        category = classify_category(prompt)
        print(f"Task classified as: {category}")

        answer = ""
        # Route to Local spaCy NER first if category is NER
        if category == "ner" and SPACY_AVAILABLE:
            try:
                answer = run_local_ner(prompt)
                print(f"Task {task_id} processed locally via spaCy.")
            except Exception as err:
                print(f"Warning: Local spaCy NER failed ({err}). Falling back to Fireworks.")
                category = "ner_fallback"

        # Route to Fireworks API if not processed locally
        if not answer:
            # Determine correct prompts and token restrictions
            if category == "ner_fallback" or category == "ner":
                system_prompt = "Extract all named entities and their types (Person, Org, Location, Date). Format as a comma-separated list of Name (Type)."
                max_tokens = 150
            else:
                system_prompt, max_tokens = get_system_prompt_and_limit(category)

            try:
                answer = call_fireworks(
                    base_url=base_url,
                    api_key=api_key,
                    model=model,
                    system_prompt=system_prompt,
                    user_prompt=prompt,
                    max_tokens=max_tokens
                )
                print(f"Task {task_id} completed via Fireworks API.")
            except Exception as err:
                print(f"Error calling Fireworks API for task {task_id}: {err}", file=sys.stderr)
                # Fail gracefully by providing a standard fallback instead of crashing the container
                answer = "Error: Failed to generate response from provider."

        results.append({
            "task_id": task_id,
            "answer": answer
        })

    # Write output before exiting
    with open(output_path, "w") as f:
        json.dump(results, f, indent=2)

    print(f"Successfully wrote results to {output_path}. Exiting.")
    sys.exit(0)


if __name__ == "__main__":
    main()
