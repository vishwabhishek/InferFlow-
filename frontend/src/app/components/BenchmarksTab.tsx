import React, { useState } from "react";
import styles from "./BenchmarksTab.module.css";

interface ReplayResult {
  policy_name: string;
  preference: string;
  total_cost: number;
  total_latency: number;
  tokens_saved: number;
  path_distribution: {
    local: number;
    cloud: number;
    hybrid: number;
    cache: number;
  };
}

interface ReplayResponse {
  status: string;
  total_simulated: number;
  results: ReplayResult[];
}

export default function BenchmarksTab() {
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<ReplayResponse | null>(null);
  const [error, setError] = useState("");

  const handleRunReplay = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await fetch("http://localhost:8000/api/benchmark/replay", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({})
      });
      if (res.ok) {
        const result = await res.json();
        setData(result);
      } else {
        setError("Failed to process simulation on the backend.");
      }
    } catch (err) {
      console.error(err);
      setError("Failed to connect to the backend server.");
    } finally {
      setLoading(false);
    }
  };

  // Find lowest cost policy to highlight as optimal
  const getOptimalPolicyName = (results: ReplayResult[]) => {
    let optimal = results[0];
    for (const r of results) {
      if (r.total_cost < optimal.total_cost && r.preference !== "actual") {
        optimal = r;
      }
    }
    return optimal.total_cost === results[0].total_cost ? null : optimal.policy_name;
  };

  const optimalPolicy = data && data.results.length > 0 ? getOptimalPolicyName(data.results) : null;

  return (
    <div className={styles.container}>
      {/* Intro Banner */}
      <div className={styles.introCard}>
        <div className={styles.introText}>
          <h3 className={styles.introTitle}>Policy Replay Simulator</h3>
          <p className={styles.introDesc}>
            Run trace benchmarks to evaluate alternate routing weights (alpha, beta, gamma) against your historical query logs. This simulator replays past transactions to project cost savings, latency offsets, and local/cloud routing distribution.
          </p>
        </div>
        <button
          onClick={handleRunReplay}
          className={styles.btnReplay}
          disabled={loading}
        >
          {loading ? "Replaying Logs..." : "Run Policy Replay Simulation"}
        </button>
      </div>

      {error && (
        <div style={{ color: "var(--danger)", fontSize: "14px", fontWeight: "600" }}>
          ⚠️ {error}
        </div>
      )}

      {/* Results View */}
      {data && (
        <div className={styles.resultsGrid}>
          {/* Main Comparison Table */}
          <div className={styles.tableCard}>
            <span className={styles.cardTitle}>
              Traffic Replay Scorecard ({data.total_simulated} Historical Queries Replayed)
            </span>
            <div style={{ overflowX: "auto", marginTop: "12px" }}>
              <table className={styles.simTable}>
                <thead>
                  <tr>
                    <th>Routing Policy Strategy</th>
                    <th>Escalation Mode</th>
                    <th>Total Cost</th>
                    <th>Savings vs History</th>
                    <th>Avg Latency</th>
                    <th>Total Tokens Saved</th>
                  </tr>
                </thead>
                <tbody>
                  {data.results.map((result) => {
                    const actualCost = data.results[0].total_cost;
                    const savings = actualCost - result.total_cost;
                    const isOptimal = optimalPolicy === result.policy_name;
                    const isActual = result.preference === "actual";

                    return (
                      <tr
                        key={result.policy_name}
                        className={isOptimal ? styles.bestHighlight : ""}
                      >
                        <td style={{ fontWeight: "600", color: isOptimal ? "var(--success)" : "#fff" }}>
                          {result.policy_name} {isOptimal && <span className={styles.bestBadge}>Optimal Cost</span>}
                        </td>
                        <td>
                          <span className={styles.policyBadge}>{result.preference}</span>
                        </td>
                        <td style={{ fontFamily: "var(--font-code)" }}>
                          ${result.total_cost.toFixed(6)}
                        </td>
                        <td className={styles.savingsText}>
                          {isActual 
                            ? "—" 
                            : savings > 0 
                              ? `+$${savings.toFixed(6)}` 
                              : savings < 0 
                                ? `-$${Math.abs(savings).toFixed(6)}`
                                : "$0.00"
                          }
                        </td>
                        <td style={{ fontFamily: "var(--font-code)" }}>
                          {result.total_latency.toFixed(2)}s
                        </td>
                        <td>
                          {result.tokens_saved.toLocaleString()} tokens
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>

          {/* Distribution Segment Bars */}
          {data.results.map((result) => {
            const total = 
              result.path_distribution.local +
              result.path_distribution.cloud +
              result.path_distribution.hybrid +
              result.path_distribution.cache;

            const getPercent = (val: number) => {
              if (total === 0) return 0;
              return (val / total) * 100;
            };

            const localPct = getPercent(result.path_distribution.local);
            const cloudPct = getPercent(result.path_distribution.cloud);
            const hybridPct = getPercent(result.path_distribution.hybrid);
            const cachePct = getPercent(result.path_distribution.cache);

            return (
              <div key={result.policy_name + "_dist"} className={styles.metricsOverviewCard}>
                <span style={{ fontSize: "14px", fontWeight: "600", color: "#fff" }}>
                  {result.policy_name} Node Distribution
                </span>
                
                <div className={styles.segmentBar}>
                  <div
                    className={styles.segment}
                    style={{ width: `${localPct}%`, backgroundColor: "var(--primary)" }}
                    title={`Local: ${result.path_distribution.local}`}
                  />
                  <div
                    className={styles.segment}
                    style={{ width: `${cloudPct}%`, backgroundColor: "var(--cloud)" }}
                    title={`Cloud: ${result.path_distribution.cloud}`}
                  />
                  <div
                    className={styles.segment}
                    style={{ width: `${hybridPct}%`, backgroundColor: "var(--hybrid)" }}
                    title={`Hybrid: ${result.path_distribution.hybrid}`}
                  />
                  <div
                    className={styles.segment}
                    style={{ width: `${cachePct}%`, backgroundColor: "var(--success)" }}
                    title={`Cache: ${result.path_distribution.cache}`}
                  />
                </div>

                <ul className={styles.legendList}>
                  <li className={styles.legendItem}>
                    <span className={styles.legendDot} style={{ backgroundColor: "var(--primary)" }} />
                    <span>Local: {result.path_distribution.local} ({Math.round(localPct)}%)</span>
                  </li>
                  <li className={styles.legendItem}>
                    <span className={styles.legendDot} style={{ backgroundColor: "var(--cloud)" }} />
                    <span>Cloud: {result.path_distribution.cloud} ({Math.round(cloudPct)}%)</span>
                  </li>
                  <li className={styles.legendItem}>
                    <span className={styles.legendDot} style={{ backgroundColor: "var(--hybrid)" }} />
                    <span>Hybrid: {result.path_distribution.hybrid} ({Math.round(hybridPct)}%)</span>
                  </li>
                  <li className={styles.legendItem}>
                    <span className={styles.legendDot} style={{ backgroundColor: "var(--success)" }} />
                    <span>Cache: {result.path_distribution.cache} ({Math.round(cachePct)}%)</span>
                  </li>
                </ul>
              </div>
            );
          })}
        </div>
      )}

      {!data && !loading && (
        <div style={{ textAlign: "center", padding: "60px", color: "var(--text-muted)", background: "rgba(255,255,255,0.01)", border: "1px dashed rgba(255,255,255,0.05)", borderRadius: "10px" }}>
          Click the button above to run the offline simulation suite over logged query traffic.
        </div>
      )}
    </div>
  );
}
