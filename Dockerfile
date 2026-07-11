FROM python:3.10-slim

# Enforce platform build standard
# Build target: linux/amd64

# Install basic system build dependencies if needed, then clean up to reduce image size
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Set up working directory
WORKDIR /app

# Copy requirements and install
COPY requirements_submission.txt .
RUN pip install --no-cache-dir -r requirements_submission.txt

# Pre-download spaCy English language pipeline at build time
RUN pip install https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.7.1/en_core_web_sm-3.7.1-py3-none-any.whl

# Create target directories required by evaluation harness
RUN mkdir -p /input /output

# Copy the execution script
COPY submission_agent.py .
RUN chmod +x submission_agent.py

# Entrypoint target executes our submission agent
ENTRYPOINT ["python", "/app/submission_agent.py"]
