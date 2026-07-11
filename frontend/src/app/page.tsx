"use client";

import React, { useState, useEffect, useCallback } from "react";
import DashboardStats from "./components/DashboardStats";
import ChatPanel from "./components/ChatPanel";
import DecisionTrace from "./components/DecisionTrace";
import SettingsPanel from "./components/SettingsPanel";
import BenchmarksTab from "./components/BenchmarksTab";
import styles from "./page.module.css";

export default function Home() {
  const [activeTab, setActiveTab] = useState<"dashboard" | "settings" | "benchmarks">("dashboard");
  const [stats, setStats] = useState<any>(null);
  const [activeTrace, setActiveTrace] = useState<any>(null);
  const [backendHealthy, setBackendHealthy] = useState<boolean>(true);

  // Memoize fetching stats so it can be safely passed to child handlers
  const fetchStats = useCallback(async () => {
    try {
      const res = await fetch("http://localhost:8000/api/stats");
      if (res.ok) {
        const data = await res.json();
        setStats(data);
        setBackendHealthy(true);
      } else {
        setBackendHealthy(false);
      }
    } catch (err) {
      console.error("Error fetching stats:", err);
      setBackendHealthy(false);
    }
  }, []);

  // Poll CPU and Memory every 5 seconds
  useEffect(() => {
    fetchStats();
    const interval = setInterval(fetchStats, 5000);
    return () => clearInterval(interval);
  }, [fetchStats]);

  const handleRouteMeta = (meta: any) => {
    setActiveTrace(meta);
  };

  const handleNewMessageSent = () => {
    // Clear trace when user submits a new prompt
    setActiveTrace(null);
  };

  return (
    <div className={styles.appLayout}>
      {/* Navigation Header */}
      <header className={styles.header}>
        <div className={`container ${styles.headerContainer}`}>
          <div className={styles.logoRow}>
            <span className={styles.logoIcon}>⚡</span>
            <span className={styles.logoText}>InferFlow AI</span>
          </div>

          <div className={styles.navRow}>
            <button
              onClick={() => setActiveTab("dashboard")}
              className={`${styles.navTab} ${activeTab === "dashboard" ? styles.navTabActive : ""}`}
            >
              Dashboard Metrics
            </button>
            <button
              onClick={() => setActiveTab("benchmarks")}
              className={`${styles.navTab} ${activeTab === "benchmarks" ? styles.navTabActive : ""}`}
            >
              Policy Benchmarks
            </button>
            <button
              onClick={() => setActiveTab("settings")}
              className={`${styles.navTab} ${activeTab === "settings" ? styles.navTabActive : ""}`}
            >
              System Settings
            </button>
          </div>

          <div className={styles.statusRow}>
            <span
              className={styles.statusIndicator}
              style={{ backgroundColor: backendHealthy ? "var(--success)" : "var(--danger)" }}
            />
            <span>
              {backendHealthy 
                ? "Backend Connected" 
                : "Backend Offline (Retrying...)"}
            </span>
          </div>
        </div>
      </header>

      {/* Main Panel Content */}
      <main className={`container ${styles.mainContent}`}>
        {activeTab === "dashboard" ? (
          <div className="fade-in">
            {/* Top Level Aggregate Stats Card */}
            <DashboardStats stats={stats} />

            {/* Main Interactive Grid */}
            <div className={styles.dashboardLayout}>
              <ChatPanel
                onRouteMeta={handleRouteMeta}
                onNewMessageSent={handleNewMessageSent}
                onFeedbackLogged={fetchStats}
              />
              <DecisionTrace trace={activeTrace} />
            </div>
          </div>
        ) : activeTab === "benchmarks" ? (
          <BenchmarksTab />
        ) : (
          <SettingsPanel onSettingsSaved={fetchStats} />
        )}
      </main>

      {/* Page Footer */}
      <footer className={styles.footer}>
        <div className="container">
          <p>© 2026 InferFlow. Adaptive Inference Routing Engine. Gemma 4 & Cloud Synergy.</p>
        </div>
      </footer>
    </div>
  );
}
