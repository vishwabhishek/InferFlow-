import React from "react";
import styles from "./DecisionTrace.module.css";

interface TraceData {
  routing_path: string;
  routing_reason: string;
  privacy_level: string;
  privacy_reason: string;
  complexity: string;
  complexity_reason: string;
  confidence: number;
  confidence_reason: string;
  cost_explanation?: string;
  routing_score?: number;
  decision_formula?: string;
}

interface DecisionTraceProps {
  trace: TraceData | null;
}

export default function DecisionTrace({ trace }: DecisionTraceProps) {
  if (!trace) {
    return (
      <div className={styles.traceCard}>
        <div className={styles.traceHeader}>
          <span className={styles.traceTitle}>Routing Decision Trace</span>
        </div>
        <div className={styles.emptyState}>
          <div className={styles.emptyIcon}>🧠</div>
          <h3>Awaiting prompt routing...</h3>
          <p style={{ fontSize: "13px", marginTop: "8px", maxWidth: "240px" }}>
            Submit a query in the chat terminal to see the real-time decision pipeline trace.
          </p>
        </div>
      </div>
    );
  }

  // Determine dots color based on levels
  const getPrivacyDotClass = (level: string) => {
    if (level === "critical") return styles.stepDotCritical;
    if (level === "warning") return styles.stepDotWarning;
    return styles.stepDotSuccess;
  };

  const getComplexityDotClass = (complexity: string) => {
    if (complexity === "high") return styles.stepDotCritical;
    if (complexity === "medium") return styles.stepDotWarning;
    return styles.stepDotSuccess;
  };

  const getConfidenceDotClass = (score: number) => {
    if (score >= 0.7) return styles.stepDotSuccess;
    if (score >= 0.4) return styles.stepDotWarning;
    return styles.stepDotCritical;
  };

  return (
    <div className={`${styles.traceCard} fade-in`}>
      <div className={styles.traceHeader}>
        <span className={styles.traceTitle}>Routing Decision Trace</span>
        <div className={styles.activeIndicator}>
          <span className="pulse-active">●</span>
          <span>Trace Captured</span>
        </div>
      </div>

      <div className={`${styles.timeline} ${styles.timelineActive}`}>
        {/* Step 1: Privacy Scanner */}
        <div className={styles.stepNode}>
          <div className={`${styles.stepDot} ${getPrivacyDotClass(trace.privacy_level)}`} />
          <div className={styles.stepHeader}>
            <span className={styles.stepTitle}>Step 1: PII & Safety Scan</span>
            <span className={`badge badge-${trace.privacy_level}`}>
              {trace.privacy_level}
            </span>
          </div>
          <div className={styles.stepDetails}>
            {trace.privacy_reason || "Prompt scanned. No private tokens detected."}
          </div>
        </div>

        {/* Step 2: Complexity Analysis */}
        <div className={styles.stepNode}>
          <div className={`${styles.stepDot} ${getComplexityDotClass(trace.complexity)}`} />
          <div className={styles.stepHeader}>
            <span className={styles.stepTitle}>Step 2: Task Complexity</span>
            <span className={`badge badge-${trace.complexity === 'high' ? 'critical' : trace.complexity === 'medium' ? 'warning' : 'safe'}`}>
              {trace.complexity} complexity
            </span>
          </div>
          <div className={styles.stepDetails}>
            {trace.complexity_reason || "Determined by Gemma 4 prompt analysis."}
          </div>
        </div>

        {/* Step 3: Confidence Score */}
        <div className={styles.stepNode}>
          <div className={`${styles.stepDot} ${getConfidenceDotClass(trace.confidence)}`} />
          <div className={styles.stepHeader}>
            <span className={styles.stepTitle}>Step 3: Gemma 4 Capability Score</span>
            <span className="badge badge-local" style={{ backgroundColor: "rgba(168, 85, 247, 0.15)" }}>
              {Math.round(trace.confidence * 100)}% Match
            </span>
          </div>
          <div className={styles.stepDetails}>
            {trace.confidence_reason || "Gemma 4 evaluated self-competency for query domain."}
          </div>
        </div>

        {/* Step 4: Routing Math & Decision */}
        <div className={styles.stepNode}>
          <div className={`${styles.stepDot} ${styles.stepDotActive}`} />
          <div className={styles.stepHeader}>
            <span className={styles.stepTitle}>Step 4: Optimization Math & Routing</span>
            <span className={`badge badge-${trace.routing_path}`}>
              {trace.routing_path}
            </span>
          </div>
          <div className={styles.stepDetails}>
            <p style={{ marginBottom: "6px" }}>{trace.routing_reason}</p>
            
            {/* Logic Card detailing the router agent's weights and formula */}
            <div className={styles.mathCard}>
              <div className={styles.mathTitle}>Routing Logic Scorecard</div>
              {trace.privacy_level === "critical" ? (
                <div className={styles.mathFormula}>
                  Privacy Override: Critical PII -&gt; FORCE LOCAL
                </div>
              ) : trace.routing_path === "cache" ? (
                <div className={styles.mathFormula}>
                  Cosine Similarity Hit &gt; 0.88 -&gt; SERVE CACHED
                </div>
              ) : (
                <>
                  <div className={styles.mathFormula}>
                    Local Score Threshold: {(trace.confidence * 1.5).toFixed(2)} vs Cloud Requirement
                  </div>
                  <div className={styles.mathExplain}>
                    Optimized weights (Quality, Cost, Latency) combined with complexity difficulty determine final execution node.
                  </div>
                </>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
