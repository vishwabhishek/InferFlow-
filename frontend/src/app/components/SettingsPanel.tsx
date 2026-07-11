import React, { useState, useEffect } from "react";
import styles from "./SettingsPanel.module.css";

interface SettingsData {
  fireworks_api_key: string;
  openai_api_key: string;
  confidence_threshold: number;
  privacy_threshold: string;
  cost_weight: number;
  latency_weight: number;
  quality_weight: number;
}

interface SettingsPanelProps {
  onSettingsSaved: () => void;
}

export default function SettingsPanel({ onSettingsSaved }: SettingsPanelProps) {
  const [settings, setSettings] = useState<SettingsData>({
    fireworks_api_key: "",
    openai_api_key: "",
    confidence_threshold: 0.50,
    privacy_threshold: "warning",
    cost_weight: 0.40,
    latency_weight: 0.30,
    quality_weight: 0.30
  });

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [successMsg, setSuccessMsg] = useState("");

  useEffect(() => {
    fetchSettings();
  }, []);

  const fetchSettings = async () => {
    try {
      const res = await fetch("http://localhost:8000/api/settings");
      if (res.ok) {
        const data = await res.json();
        setSettings(data);
      }
    } catch (err) {
      console.error("Error loading settings:", err);
    } finally {
      setLoading(false);
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSuccessMsg("");
    try {
      const res = await fetch("http://localhost:8000/api/settings", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(settings)
      });
      if (res.ok) {
        setSuccessMsg("✓ System settings saved successfully!");
        onSettingsSaved();
        setTimeout(() => setSuccessMsg(""), 3000);
      }
    } catch (err) {
      console.error("Error saving settings:", err);
    } finally {
      setSaving(false);
    }
  };

  const handleWeightChange = (key: keyof SettingsData, val: number) => {
    setSettings(prev => ({
      ...prev,
      [key]: val
    }));
  };

  const weightsSum = Number((settings.cost_weight + settings.latency_weight + settings.quality_weight).toFixed(2));
  const isSumValid = Math.abs(weightsSum - 1.0) < 0.01;

  if (loading) {
    return (
      <div className={styles.settingsCard}>
        <div style={{ textAlign: "center", padding: "40px", color: "var(--text-muted)" }}>
          Loading engine parameters...
        </div>
      </div>
    );
  }

  return (
    <form onSubmit={handleSave} className={styles.settingsCard}>
      <div className={styles.settingsHeader}>
        <span className={styles.settingsTitle}>InferFlow Decision Engine Configuration</span>
      </div>

      <div className={styles.formGrid}>
        {/* Left Column: API Keys & General */}
        <div className={styles.section}>
          <span className={styles.sectionTitle}>Inference Provider API Keys</span>
          
          <div className={styles.formGroup}>
            <div className={styles.labelRow}>
              <span className={styles.label}>Fireworks AI API Key</span>
            </div>
            <input
              type="password"
              value={settings.fireworks_api_key}
              onChange={(e) => setSettings(prev => ({ ...prev, fireworks_api_key: e.target.value }))}
              placeholder={settings.fireworks_api_key ? "••••••••••••••••" : "Paste Fireworks Key (Optional - Fallbacks to Simulated Mode)"}
              className="input-field"
            />
            <span className={styles.helperText}>
              Enables real Fireworks AI cloud inference (e.g. Llama-3-70B).
            </span>
          </div>

          <div className={styles.formGroup}>
            <div className={styles.labelRow}>
              <span className={styles.label}>OpenAI API Key</span>
            </div>
            <input
              type="password"
              value={settings.openai_api_key}
              onChange={(e) => setSettings(prev => ({ ...prev, openai_api_key: e.target.value }))}
              placeholder={settings.openai_api_key ? "••••••••••••••••" : "Paste OpenAI Key (Optional)"}
              className="input-field"
            />
            <span className={styles.helperText}>
              Enables GPT-4o-mini cloud backups.
            </span>
          </div>

          <span className={styles.sectionTitle} style={{ marginTop: "12px" }}>Safety Policy</span>
          <div className={styles.formGroup}>
            <div className={styles.labelRow}>
              <span className={styles.label}>PII Strictness Limit</span>
            </div>
            <select
              value={settings.privacy_threshold}
              onChange={(e) => setSettings(prev => ({ ...prev, privacy_threshold: e.target.value }))}
              className="input-field"
              style={{ background: "var(--bg-input)", color: "#fff" }}
            >
              <option value="warning">Warning Threshold (Route Local on Emails/Secrets)</option>
              <option value="critical">Critical Only (Allow Emails to Cloud, Force Local on Secrets)</option>
            </select>
          </div>
        </div>

        {/* Right Column: Routing Logic Math */}
        <div className={styles.section}>
          <span className={styles.sectionTitle}>Decision Threshold Heuristics</span>

          <div className={styles.formGroup}>
            <div className={styles.labelRow}>
              <span className={styles.label}>Base Local Confidence Threshold</span>
              <span className={styles.valDisplay}>{settings.confidence_threshold.toFixed(2)}</span>
            </div>
            <input
              type="range"
              min="0.10"
              max="0.90"
              step="0.05"
              value={settings.confidence_threshold}
              onChange={(e) => setSettings(prev => ({ ...prev, confidence_threshold: parseFloat(e.target.value) }))}
              className={styles.slider}
            />
            <span className={styles.helperText}>
              Adjusts model escalation. Higher means more queries go to Cloud to guarantee quality. Automatically tuned by feedback ratings.
            </span>
          </div>

          <div className={styles.formGroup}>
            <div className={styles.labelRow}>
              <span className={styles.label}>Routing Priority Weighting</span>
              <span 
                className={styles.valDisplay} 
                style={{ color: isSumValid ? "var(--success)" : "var(--danger)" }}
              >
                Sum: {weightsSum} (Target: 1.0)
              </span>
            </div>
            
            <div className={styles.weightContainer}>
              <div className={styles.formGroup}>
                <div className={styles.labelRow}>
                  <span>Cost Weight</span>
                  <span className={styles.valDisplay}>{Math.round(settings.cost_weight * 100)}%</span>
                </div>
                <input
                  type="range"
                  min="0.0"
                  max="1.0"
                  step="0.05"
                  value={settings.cost_weight}
                  onChange={(e) => handleWeightChange("cost_weight", parseFloat(e.target.value))}
                  className={styles.slider}
                />
              </div>

              <div className={styles.formGroup}>
                <div className={styles.labelRow}>
                  <span>Latency Weight</span>
                  <span className={styles.valDisplay}>{Math.round(settings.latency_weight * 100)}%</span>
                </div>
                <input
                  type="range"
                  min="0.0"
                  max="1.0"
                  step="0.05"
                  value={settings.latency_weight}
                  onChange={(e) => handleWeightChange("latency_weight", parseFloat(e.target.value))}
                  className={styles.slider}
                />
              </div>

              <div className={styles.formGroup}>
                <div className={styles.labelRow}>
                  <span>Quality Weight</span>
                  <span className={styles.valDisplay}>{Math.round(settings.quality_weight * 100)}%</span>
                </div>
                <input
                  type="range"
                  min="0.0"
                  max="1.0"
                  step="0.05"
                  value={settings.quality_weight}
                  onChange={(e) => handleWeightChange("quality_weight", parseFloat(e.target.value))}
                  className={styles.slider}
                />
              </div>
            </div>
            
            {!isSumValid && (
              <span className={styles.helperText} style={{ color: "var(--danger)" }}>
                ⚠️ Weights should sum to 100% to ensure predictable mathematical routing behavior.
              </span>
            )}
          </div>
        </div>
      </div>

      <div className={styles.buttonRow}>
        {successMsg && (
          <span style={{ color: "var(--success)", alignSelf: "center", fontSize: "14px", fontWeight: "600" }}>
            {successMsg}
          </span>
        )}
        <button
          type="button"
          onClick={fetchSettings}
          className="btn btn-secondary"
          disabled={saving}
        >
          Reset Fields
        </button>
        <button
          type="submit"
          className="btn btn-primary"
          disabled={saving || !isSumValid}
        >
          {saving ? "Saving Configurations..." : "Save Decisions Config"}
        </button>
      </div>
    </form>
  );
}
