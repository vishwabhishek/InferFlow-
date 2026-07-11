import React, { useState, useEffect, useRef } from "react";
import styles from "./ChatPanel.module.css";

interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  path?: string;
  latency?: number;
  cost?: number;
  logId?: number;
  rated?: "up" | "down";
  modelName?: string;
}

interface ChatPanelProps {
  onRouteMeta: (meta: any) => void;
  onNewMessageSent: () => void;
  onFeedbackLogged: () => void;
}

export default function ChatPanel({ onRouteMeta, onNewMessageSent, onFeedbackLogged }: ChatPanelProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      role: "assistant",
      content: "Hello! I am InferFlow, your Hybrid Token-Efficient Routing Agent. Select your optimization preferences above, type a query below, and watch me determine the smartest execution path!"
    }
  ]);
  const [input, setInput] = useState("");
  const [preference, setPreference] = useState("balanced");
  const [useCache, setUseCache] = useState(true);
  const [isStreaming, setIsStreaming] = useState(false);
  const [activeResponse, setActiveResponse] = useState("");
  const [activeMeta, setActiveMeta] = useState<any>(null);
  
  // Toast notifications for learning loop updates
  const [toastText, setToastText] = useState("");
  const [showToast, setShowToast] = useState(false);

  const messageEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    messageEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, activeResponse]);

  const triggerToast = (text: string) => {
    setToastText(text);
    setShowToast(true);
    setTimeout(() => {
      setShowToast(false);
    }, 4500);
  };

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || isStreaming) return;

    const userPrompt = input.trim();
    setInput("");
    onNewMessageSent();

    // 1. Add user message
    const userMsg: ChatMessage = { role: "user", content: userPrompt };
    setMessages(prev => [...prev, userMsg]);
    
    // 2. Set streaming state
    setIsStreaming(true);
    setActiveResponse("");
    setActiveMeta(null);

    // Compile history (excluding greetings or first message if needed, but passing the last 6 messages is good practice)
    const historyPayload = messages
      .slice(-6)
      .map(m => ({
        role: m.role,
        content: m.content
      }));

    try {
      const response = await fetch("http://localhost:8000/api/route", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          prompt: userPrompt,
          optimization_preference: preference,
          history: historyPayload,
          use_cache: useCache
        })
      });

      if (!response.ok) {
        throw new Error(`Server returned code ${response.status}`);
      }

      const reader = response.body?.getReader();
      if (!reader) throw new Error("ReadableStream not supported by response");

      const decoder = new TextDecoder();
      let buffer = "";

      let currentMeta: any = null;

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        
        // Keep the last incomplete segment in buffer
        buffer = lines.pop() || "";

        for (const line of lines) {
          if (!line.trim()) continue;
          try {
            const data = JSON.parse(line);
            
            if (data.type === "meta") {
              currentMeta = data;
              setActiveMeta(data);
              onRouteMeta(data);
            } else if (data.type === "content") {
              setActiveResponse(prev => prev + data.text);
            } else if (data.type === "final") {
              // Finish stream
              const assistantMsg: ChatMessage = {
                role: "assistant",
                content: data.full_response,
                path: currentMeta?.routing_path || "local",
                latency: data.actual_latency,
                cost: data.actual_cost,
                logId: data.log_id,
                modelName: currentMeta?.model_name
              };
              setMessages(prev => [...prev, assistantMsg]);
              setActiveResponse("");
              setActiveMeta(null);
              setIsStreaming(false);
              onFeedbackLogged(); // Trigger parent stats refresh
            } else if (data.type === "error") {
              throw new Error(data.message);
            }
          } catch (err) {
            console.error("Error parsing stream line:", err);
          }
        }
      }
    } catch (error: any) {
      console.error("Routing error:", error);
      setMessages(prev => [
        ...prev,
        {
          role: "assistant",
          content: `⚠️ [System Error during Routing]: ${error.message}. Please make sure your FastAPI backend server is running on http://localhost:8000.`
        }
      ]);
      setIsStreaming(false);
    }
  };

  const handleFeedback = async (msgIndex: number, logId: number, rating: number) => {
    try {
      const response = await fetch("http://localhost:8000/api/feedback", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          log_id: logId,
          rating: rating,
          feedback_text: rating === 0 ? "Local gemma response rated down." : "Good response."
        })
      });
      const data = await response.json();
      
      if (data.status === "success") {
        setMessages(prev => {
          const updated = [...prev];
          updated[msgIndex] = {
            ...updated[msgIndex],
            rated: rating === 1 ? "up" : "down"
          };
          return updated;
        });

        // Trigger parent stats refresh
        onFeedbackLogged();

        if (rating === 0) {
          triggerToast(data.message);
        } else {
          triggerToast("✓ Thumbs up logged. Thank you for your feedback!");
        }
      }
    } catch (err) {
      console.error("Error submitting feedback:", err);
    }
  };

  const getPathLabel = (path?: string) => {
    if (!path) return "";
    switch (path) {
      case "local": return "Local (Gemma 4)";
      case "cloud": return "Cloud escalated";
      case "hybrid": return "Hybrid pipeline";
      case "cache": return "Semantic Cache hit";
      default: return path;
    }
  };

  return (
    <div className={styles.chatCard}>
      {/* Toast popup */}
      <div className={`${styles.toast} ${showToast ? styles.toastShow : ""}`}>
        {toastText}
      </div>

      <div className={styles.chatHeader}>
        <span className={styles.headerTitle}>Interactive Inference Terminal</span>
        <div className={styles.controls}>
          {/* Cache selector */}
          <label className={styles.cacheToggle}>
            <input
              type="checkbox"
              checked={useCache}
              onChange={(e) => setUseCache(e.target.checked)}
              className={styles.cacheCheckbox}
            />
            <span>Cache</span>
          </label>

          {/* Preference selector */}
          <select
            value={preference}
            onChange={(e) => setPreference(e.target.value)}
            className={styles.preferenceSelect}
            disabled={isStreaming}
          >
            <option value="balanced">Balanced</option>
            <option value="cost">Lowest Cost</option>
            <option value="latency">Fastest Latency</option>
            <option value="quality">Highest Quality</option>
            <option value="offline">Offline-First</option>
            <option value="force_cloud">Always Cloud (Direct Bypass)</option>
            <option value="force_local">Always Local (Direct Bypass)</option>
            <option value="force_hybrid">Always Hybrid (Direct Bypass)</option>
          </select>
        </div>
      </div>

      {/* Messages Feed */}
      <div className={styles.messageArea}>
        {messages.map((msg, idx) => (
          <div
            key={idx}
            className={`${styles.messageRow} ${
              msg.role === "user" ? styles.userRow : styles.assistantRow
            }`}
          >
            <div
              className={`${styles.messageBubble} ${
                msg.role === "user" ? styles.userBubble : styles.assistantBubble
              }`}
            >
              {msg.content}
            </div>

            {/* Performance Stats & Feedback row */}
            {msg.role === "assistant" && msg.path && (
              <div className={styles.metaRow}>
                <span
                  className={`badge badge-${msg.path}`}
                  style={{ transform: "scale(0.9)", transformOrigin: "left" }}
                >
                  {msg.modelName || getPathLabel(msg.path)}
                </span>
                <span>• {msg.latency?.toFixed(2)}s</span>
                {msg.cost !== undefined && msg.cost > 0 && (
                  <span>• ${msg.cost.toFixed(5)}</span>
                )}
                {msg.cost === 0 && <span>• FREE</span>}

                {/* Feedback buttons */}
                {msg.logId && !msg.rated && (
                  <div className={styles.feedbackContainer}>
                    <button
                      onClick={() => handleFeedback(idx, msg.logId!, 1)}
                      className={styles.feedbackBtn}
                      title="Good response path"
                    >
                      👍
                    </button>
                    <button
                      onClick={() => handleFeedback(idx, msg.logId!, 0)}
                      className={styles.feedbackBtn}
                      title="Bad response path"
                    >
                      👎
                    </button>
                  </div>
                )}

                {msg.rated && (
                  <span style={{ marginLeft: "4px" }}>
                    {msg.rated === "up" ? "👍 (Confirmed)" : "👎 (Threshold Tuned)"}
                  </span>
                )}
              </div>
            )}
          </div>
        ))}

        {/* Streaming active bubble */}
        {isStreaming && activeResponse && (
          <div className={`${styles.messageRow} ${styles.assistantRow}`}>
            <div className={`${styles.messageBubble} ${styles.assistantBubble}`}>
              {activeResponse}
              <span className={styles.streamingCursor}></span>
            </div>
            {activeMeta && (
              <div className={styles.metaRow}>
                <span className={`badge badge-${activeMeta.routing_path}`}>
                  Routing: {activeMeta.routing_path}...
                </span>
                <span className="pulse-active" style={{ color: "var(--accent-cyan)" }}>
                  ● Streaming...
                </span>
              </div>
            )}
          </div>
        )}
        <div ref={messageEndRef} />
      </div>

      {/* Input Form */}
      <form onSubmit={handleSend} className={styles.inputForm}>
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={
            isStreaming
              ? "Routing in progress..."
              : "Type a prompt (e.g. 'explain photosynthesis' or 'write a python sorting function')..."
          }
          className={`input-field ${styles.chatInput}`}
          disabled={isStreaming}
        />
        <button
          type="submit"
          className={`btn btn-primary ${styles.submitBtn}`}
          disabled={isStreaming || !input.trim()}
        >
          {isStreaming ? "Routing..." : "Route Prompt"}
        </button>
      </form>
    </div>
  );
}
