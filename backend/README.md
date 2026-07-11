# InferFlow Backend API Service

This is the high-performance backend routing engine for **InferFlow**, built using FastAPI, SQLite, and pytest. It exposes a standardized API endpoint, an OpenAI completions adapter, and a real-time prompt analysis pipeline.

---

## 🏗️ Project Architecture

```
backend/
├── main.py              # FastAPI application server & REST endpoints
├── router_agent.py      # Core routing policy logic & QoS optimization
├── database.py          # SQLAlchemy SQLite connection setup
├── models.py            # SQLite database tables (InferenceLog, Settings)
├── schemas.py           # Pydantic validation request/response schemas
├── cli.py               # Command-line interface for daemon management
├── requirements.txt     # Python package dependencies
│
├── analyzers/           # Prompt Analysis Modules
│   ├── cache.py         # Cosine similarity semantic caching (SQLite)
│   ├── complexity.py    # Multi-category token complexity scanning
│   ├── confidence.py    # Local model self-confidence classification
│   ├── cost_estimator.py# Projected token calculation & cloud API cost estimation
│   └── privacy.py       # PII regex scanner for credentials, SSN, API keys
│
├── inference/           # LLM Providers Interfaces
│   ├── ollama_client.py # Local model adapter (ROCm HIP-accelerated)
│   └── cloud_client.py  # Remote cloud model adapter (Fireworks AI/OpenAI)
│
└── tests/               # Pytest Unit Test Suite
    ├── conftest.py      # Database fixtures & test client config
    └── test_backend.py  # 11 unit test assertions
```

---

## 💾 Database Schema

InferFlow logs transaction telemetry into a local SQLite database (`inferflow.db`). The core tables include:

### 1. `InferenceLog` Table
- `id` (Integer, Primary Key)
- `prompt` (Text)
- `response` (Text)
- `routing_path` (String: `local`, `cloud`, `hybrid`, or `cache`)
- `model_name` (String)
- `latency` (Float)
- `cost` (Float)
- `complexity` (String)
- `category` (String)
- `confidence` (Float)
- `pii_blocked` (Boolean)
- `user_rating` (Integer: `0` for thumbs-down, `1` for thumbs-up)
- `timestamp` (DateTime)

### 2. `Settings` Table
- `key` (String, Primary Key)
- `value` (Text)

---

## 🛠️ REST API Endpoints

### 1. Unified Inference
- **`POST /api/route`**
  - Evaluates user prompts in real-time and routes them.
  - Returns a Chunked Server-Sent Events (SSE) stream (`text/event-stream`).

### 2. OpenAI Compatibility Adapter
- **`POST /v1/chat/completions`**
  - OpenAI-compatible endpoint that can be pointed to by standard IDE extensions (e.g. VS Code, Cursor) and CLI tools.
  - Supports both streaming (`stream: true`) and non-streaming responses.

### 3. Policy Replay Simulation
- **`POST /api/benchmark/replay`**
  - Takes a dictionary of custom QoS weights and simulates historical savings against logged inference entries.

### 4. Telemetry Metrics
- **`GET /metrics`**
  - Exposes Prometheus-format counters and histograms for scraping.

---

## 🚀 How to Run & Manage the Daemon

### Start the Service in the Background
```bash
python cli.py daemon start
```

### Check Server Status
```bash
python cli.py daemon status
```

### Update Configuration via CLI
```bash
python cli.py config set confidence_threshold 0.70
```

### Stop the Service
```bash
python cli.py daemon stop
```

---

## 🧪 Unit Tests
Run the pytest suite to verify logic health:
```bash
pytest tests/test_backend.py -v
```
