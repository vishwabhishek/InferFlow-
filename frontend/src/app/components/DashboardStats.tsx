import React from "react";
import styles from "./DashboardStats.module.css";

interface PathDistribution {
  local: number;
  cloud: number;
  hybrid: number;
  cache: number;
}

interface StatsData {
  total_queries: number;
  path_distribution: PathDistribution;
  total_tokens: number;
  tokens_saved: number;
  total_cost: number;
  cost_saved: number;
  avg_latency: number;
  avg_local_latency: number;
  avg_cloud_latency: number;
  cpu_utilization: number;
  memory_utilization: number;
}

interface DashboardStatsProps {
  stats: StatsData | null;
}

export default function DashboardStats({ stats }: DashboardStatsProps) {
  // Safe fallbacks
  const data = stats || {
    total_queries: 0,
    path_distribution: { local: 0, cloud: 0, hybrid: 0, cache: 0 },
    total_tokens: 0,
    tokens_saved: 0,
    total_cost: 0,
    cost_saved: 0,
    avg_latency: 0,
    avg_local_latency: 0,
    avg_cloud_latency: 0,
    cpu_utilization: 0,
    memory_utilization: 0
  };

  const total = data.total_queries || 1; // avoid divide by zero
  const localVal = data.path_distribution.local;
  const cloudVal = data.path_distribution.cloud;
  const hybridVal = data.path_distribution.hybrid;
  const cacheVal = data.path_distribution.cache;

  const localPct = localVal / total;
  const cloudPct = cloudVal / total;
  const hybridPct = hybridVal / total;
  const cachePct = cacheVal / total;

  // Circumference for radius 40 circle is 2 * pi * 40 = 251.327
  const CIRCUMFERENCE = 251.327;

  // Segment stroke values
  const localStroke = localPct * CIRCUMFERENCE;
  const cloudStroke = cloudPct * CIRCUMFERENCE;
  const hybridStroke = hybridPct * CIRCUMFERENCE;
  const cacheStroke = cachePct * CIRCUMFERENCE;

  // Segment offsets (going clockwise, starting top)
  const localOffset = 0;
  const cloudOffset = localStroke;
  const hybridOffset = localStroke + cloudStroke;
  const cacheOffset = localStroke + cloudStroke + hybridStroke;

  const localPctStr = `${Math.round(localPct * 100)}%`;
  const cloudPctStr = `${Math.round(cloudPct * 100)}%`;
  const hybridPctStr = `${Math.round(hybridPct * 100)}%`;
  const cachePctStr = `${Math.round(cachePct * 100)}%`;

  return (
    <div className="fade-in">
      {/* 4-Column Stats Grid */}
      <div className={styles.statsGrid}>
        <div className={styles.statCard}>
          <span className={styles.statTitle}>Total Transactions</span>
          <span className={styles.statValue}>{data.total_queries}</span>
          <div className={styles.statSub}>
            <span>Active routing log size</span>
          </div>
        </div>

        <div className={styles.statCard}>
          <span className={styles.statTitle}>Tokens Saved (Local/Cache)</span>
          <span className={styles.statValue}>
            {data.tokens_saved.toLocaleString()}
          </span>
          <div className={styles.statSub}>
            <span className={styles.trendingUp}>
              ▲ {data.total_tokens > 0 ? Math.round((data.tokens_saved / data.total_tokens) * 100) : 0}%
            </span>
            <span>of total processed</span>
          </div>
        </div>

        <div className={styles.statCard}>
          <span className={styles.statTitle}>Inference Cost Saved</span>
          <span className={styles.statValue}>
            ${data.cost_saved.toFixed(4)}
          </span>
          <div className={styles.statSub}>
            <span className={styles.trendingUp}>
              ▲ Est. Cloud comparison
            </span>
          </div>
        </div>

        <div className={styles.statCard}>
          <span className={styles.statTitle}>Average Latency</span>
          <span className={styles.statValue}>{data.avg_latency.toFixed(2)}s</span>
          <div className={styles.statSub}>
            <span>Lcl: {data.avg_local_latency.toFixed(1)}s | Cld: {data.avg_cloud_latency.toFixed(1)}s</span>
          </div>
        </div>
      </div>

      {/* Visual Analytics & Hardware Monitoring Grid */}
      <div className={styles.visualsGrid}>
        {/* Donut Chart Card */}
        <div className={styles.chartCard}>
          <div className={styles.chartHeader}>
            <span className={styles.chartTitle}>Inference Routing Distribution</span>
          </div>
          <div className={styles.chartBody}>
            <div className={styles.donutWrapper}>
              <svg width="120" height="120" viewBox="0 0 100 100">
                {/* Background Track */}
                <circle
                  cx="50"
                  cy="50"
                  r="40"
                  fill="transparent"
                  stroke="rgba(255,255,255,0.03)"
                  strokeWidth="8"
                />
                
                {/* Segments (drawn clockwise from top) */}
                {data.total_queries > 0 ? (
                  <>
                    {/* Local (Purple) */}
                    {localStroke > 0 && (
                      <circle
                        cx="50"
                        cy="50"
                        r="40"
                        fill="transparent"
                        stroke="hsl(263, 90%, 65%)"
                        strokeWidth="8"
                        strokeDasharray={`${localStroke} ${CIRCUMFERENCE - localStroke}`}
                        strokeDashoffset={-localOffset}
                        transform="rotate(-90 50 50)"
                        strokeLinecap="round"
                        style={{ transition: "stroke-dasharray 0.5s ease" }}
                      />
                    )}

                    {/* Cloud (Indigo) */}
                    {cloudStroke > 0 && (
                      <circle
                        cx="50"
                        cy="50"
                        r="40"
                        fill="transparent"
                        stroke="hsl(239, 84%, 67%)"
                        strokeWidth="8"
                        strokeDasharray={`${cloudStroke} ${CIRCUMFERENCE - cloudStroke}`}
                        strokeDashoffset={-cloudOffset}
                        transform="rotate(-90 50 50)"
                        strokeLinecap="round"
                        style={{ transition: "stroke-dasharray 0.5s ease" }}
                      />
                    )}

                    {/* Hybrid (Cyan) */}
                    {hybridStroke > 0 && (
                      <circle
                        cx="50"
                        cy="50"
                        r="40"
                        fill="transparent"
                        stroke="hsl(186, 94%, 50%)"
                        strokeWidth="8"
                        strokeDasharray={`${hybridStroke} ${CIRCUMFERENCE - hybridStroke}`}
                        strokeDashoffset={-hybridOffset}
                        transform="rotate(-90 50 50)"
                        strokeLinecap="round"
                        style={{ transition: "stroke-dasharray 0.5s ease" }}
                      />
                    )}

                    {/* Cache (Teal) */}
                    {cacheStroke > 0 && (
                      <circle
                        cx="50"
                        cy="50"
                        r="40"
                        fill="transparent"
                        stroke="hsl(160, 84%, 42%)"
                        strokeWidth="8"
                        strokeDasharray={`${cacheStroke} ${CIRCUMFERENCE - cacheStroke}`}
                        strokeDashoffset={-cacheOffset}
                        transform="rotate(-90 50 50)"
                        strokeLinecap="round"
                        style={{ transition: "stroke-dasharray 0.5s ease" }}
                      />
                    )}
                  </>
                ) : (
                  <circle
                    cx="50"
                    cy="50"
                    r="40"
                    fill="transparent"
                    stroke="rgba(255,255,255,0.06)"
                    strokeWidth="8"
                  />
                )}
              </svg>
              <div className={styles.donutCenter}>
                <span className={styles.donutVal}>
                  {data.total_queries > 0 
                    ? Math.round(((localVal + cacheVal) / total) * 100) 
                    : 0}%
                </span>
                <br />
                <span className={styles.donutLabel}>Local</span>
              </div>
            </div>

            {/* Legend */}
            <div className={styles.legendList}>
              <div className={styles.legendItem}>
                <div className={styles.legendLabel}>
                  <div className={styles.colorDot} style={{ backgroundColor: "hsl(263, 90%, 65%)" }}></div>
                  <span>Local (Gemma 4)</span>
                </div>
                <span className={styles.legendVal}>{localVal} ({localPctStr})</span>
              </div>
              <div className={styles.legendItem}>
                <div className={styles.legendLabel}>
                  <div className={styles.colorDot} style={{ backgroundColor: "hsl(239, 84%, 67%)" }}></div>
                  <span>Cloud Escalated</span>
                </div>
                <span className={styles.legendVal}>{cloudVal} ({cloudPctStr})</span>
              </div>
              <div className={styles.legendItem}>
                <div className={styles.legendLabel}>
                  <div className={styles.colorDot} style={{ backgroundColor: "hsl(186, 94%, 50%)" }}></div>
                  <span>Hybrid Pipeline</span>
                </div>
                <span className={styles.legendVal}>{hybridVal} ({hybridPctStr})</span>
              </div>
              <div className={styles.legendItem}>
                <div className={styles.legendLabel}>
                  <div className={styles.colorDot} style={{ backgroundColor: "hsl(160, 84%, 42%)" }}></div>
                  <span>Semantic Cache</span>
                </div>
                <span className={styles.legendVal}>{cacheVal} ({cachePctStr})</span>
              </div>
            </div>
          </div>
        </div>

        {/* Hardware Resource Monitor Card */}
        <div className={styles.chartCard}>
          <div className={styles.chartHeader}>
            <span className={styles.chartTitle}>Local Device Telemetry</span>
          </div>
          <div className={styles.chartBody} style={{ padding: "10px 0" }}>
            <div className={styles.systemGrid}>
              <div className={styles.sysMeter}>
                <div className={styles.sysHeader}>
                  <span className={styles.sysTitle}>Host CPU Utilization</span>
                  <span className={styles.sysVal}>{Math.round(data.cpu_utilization)}%</span>
                </div>
                <div className={styles.progressBarTrack}>
                  <div
                    className={styles.progressBarFill}
                    style={{ 
                      width: `${data.cpu_utilization}%`,
                      background: "linear-gradient(90deg, hsl(239, 84%, 67%) 0%, hsl(263, 90%, 65%) 100%)"
                    }}
                  ></div>
                </div>
              </div>

              <div className={styles.sysMeter}>
                <div className={styles.sysHeader}>
                  <span className={styles.sysTitle}>Host Memory Utilization</span>
                  <span className={styles.sysVal}>{Math.round(data.memory_utilization)}%</span>
                </div>
                <div className={styles.progressBarTrack}>
                  <div
                    className={styles.progressBarFill}
                    style={{ 
                      width: `${data.memory_utilization}%`,
                      background: "linear-gradient(90deg, hsl(186, 94%, 50%) 0%, hsl(160, 84%, 42%) 100%)"
                    }}
                  ></div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
