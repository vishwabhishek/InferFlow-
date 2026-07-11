#!/usr/bin/env python3
import os
import json
import subprocess
import sys

def main():
    print("=== Running Local Submission Agent Test ===")

    # 1. Read API Key from backend/.env
    api_key = None
    env_path = "/home/abhishek-vishwakarma/Documents/AMD_Dev/backend/.env"
    if os.path.exists(env_path):
        with open(env_path, "r") as f:
            for line in f:
                if line.startswith("FIREWORKS_API_KEY="):
                    api_key = line.split("=")[1].strip()
                    break

    if not api_key:
        print("Error: Could not extract FIREWORKS_API_KEY from backend/.env")
        sys.exit(1)

    # 2. Setup mock environment variables for Fireworks
    test_env = os.environ.copy()
    test_env["FIREWORKS_API_KEY"] = api_key
    test_env["FIREWORKS_BASE_URL"] = "https://api.fireworks.ai/inference/v1"
    test_env["ALLOWED_MODELS"] = "accounts/fireworks/models/glm-5p2"

    # 3. Clean any existing output
    output_file = "/home/abhishek-vishwakarma/Documents/AMD_Dev/output/results.json"
    if os.path.exists(output_file):
        os.remove(output_file)

    # 4. Run the submission agent script locally
    agent_path = "/home/abhishek-vishwakarma/Documents/AMD_Dev/submission_agent.py"
    print(f"Running agent script: {agent_path}")
    try:
        result = subprocess.run(
            ["/home/abhishek-vishwakarma/Documents/AMD_Dev/backend/.venv/bin/python", agent_path],
            env=test_env,
            capture_output=True,
            text=True,
            check=True
        )
        print("Agent Stdout:")
        print(result.stdout)
    except subprocess.CalledProcessError as e:
        print("Agent failed with exit code:", e.returncode)
        print("Agent Stderr:")
        print(e.stderr)
        print("Agent Stdout:")
        print(e.stdout)
        sys.exit(1)

    # 5. Verify results schema
    if not os.path.exists(output_file):
        print("Error: Output results.json was not generated!")
        sys.exit(1)

    with open(output_file, "r") as f:
        results = json.load(f)

    print("=== Verification Results ===")
    print(json.dumps(results, indent=2))

    # Schema assertions
    assert isinstance(results, list), "Output must be a list"
    for item in results:
        assert "task_id" in item, "Each entry must contain 'task_id'"
        assert "answer" in item, "Each entry must contain 'answer'"
        print(f"Verified: {item['task_id']} => {item['answer'][:50]}...")

    print("\n✓ Local validation succeeded! Results file is in the correct format.")

if __name__ == "__main__":
    main()
