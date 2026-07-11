# InferFlow Next.js Control Plane Dashboard

This is the interactive frontend control plane for the **InferFlow** Hybrid Token-Efficient Routing Agent. It provides real-time visualizations of prompt routing, parameter configurations, and system logs.

---

## 🎨 Architecture & Styling Design

- **Framework**: Next.js 15+ (App Router).
- **Styling**: Styled entirely using **Vanilla CSS** and **CSS Modules** (`*.module.css`) to enforce component isolation, custom HSL color tokens, and smooth micro-animations without external UI frameworks.
- **Visual Features**: Includes host hardware resource monitors, slide-out traces, and a **custom dynamic SVG donut chart** to show performance breakdown.

---

## 🔗 Backend Connectivity & API Contracts

The frontend communicates with the FastAPI backend (running by default at `http://localhost:8000`) through the following API endpoints:

1. **`GET http://localhost:8000/api/stats`**:
   - Fetches aggregate telemetry statistics (costs saved, tokens saved, routing path breakdown) for the dashboard gauges and SVG chart.
2. **`POST http://localhost:8000/api/route`**:
   - Sends the user prompt, optimization preferences, history, and cache toggles. Returns a real-time Server-Sent Events (SSE) stream of token chunks and final routing metadata.
3. **`GET/POST http://localhost:8000/api/settings`**:
   - Reads and updates backend routing settings (weights, confidence thresholds, cache parameters, and model API keys).
4. **`POST http://localhost:8000/api/feedback`**:
   - Logs user feedback (thumbs up/down) to reinforce the local confidence threshold.
5. **`POST http://localhost:8000/api/benchmark/replay`**:
   - Triggers the Policy Replay Simulator to compare projected savings under different weighting scenarios.

---

## 🚀 Getting Started

### 📥 1. Installation
Install project dependencies:
```bash
npm install
```

### ⚙️ 2. Configuration
The API endpoint is configured to default to `http://localhost:8000`. If your backend is hosted on a different host/port, you can customize the URLs in the component source files:
- [src/app/page.tsx](./src/app/page.tsx)
- [src/app/components/ChatPanel.tsx](./src/app/components/ChatPanel.tsx)
- [src/app/components/SettingsPanel.tsx](./src/app/components/SettingsPanel.tsx)
- [src/app/components/BenchmarksTab.tsx](./src/app/components/BenchmarksTab.tsx)

### 💻 3. Run Development Server
Start the dev server:
```bash
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) in your browser to view the control plane.
