"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import {
  authStatus,
  fetchIntegrations,
  fetchRecommendation,
  fetchSettings,
  formatWindow,
  login,
  logout,
  postFeedback,
  refreshAll,
  updateSettings
} from "../lib/api";
import { IntegrationStatus, Recommendation, Settings } from "../lib/types";

function Panel(props: { title: string; children: React.ReactNode }) {
  return (
    <section className="panel">
      <h2>{props.title}</h2>
      {props.children}
    </section>
  );
}

export default function Dashboard() {
  const [recommendation, setRecommendation] = useState<Recommendation | null>(null);
  const [settings, setSettings] = useState<Settings | null>(null);
  const [integrations, setIntegrations] = useState<IntegrationStatus | null>(null);
  const [status, setStatus] = useState<string>("Loading...");
  const [authenticated, setAuthenticated] = useState(false);
  const [password, setPassword] = useState("");
  const [feedbackNote, setFeedbackNote] = useState("");
  const [calendarInput, setCalendarInput] = useState("");

  async function load() {
    try {
      const isAuth = await authStatus();
      setAuthenticated(isAuth);
      if (!isAuth) {
        setStatus("Sign in to access your training dashboard");
        return;
      }
      setStatus("Loading latest recommendation...");
      const [rec, s, i] = await Promise.all([fetchRecommendation("today"), fetchSettings(), fetchIntegrations()]);
      setRecommendation(rec);
      setSettings(s);
      setIntegrations(i);
      setCalendarInput((s.preferred_calendars_json || []).join(","));
      setStatus("Live data loaded");
    } catch (err) {
      setStatus(`Error: ${(err as Error).message}`);
    }
  }

  useEffect(() => {
    void load();
  }, []);

  const sessionLabel = useMemo(() => {
    if (!recommendation) {
      return "--";
    }
    if (recommendation.recommended_duration_min === 0) {
      return recommendation.recommended_session_type;
    }
    return `${recommendation.recommended_session_type} ${recommendation.recommended_duration_min} min`;
  }, [recommendation]);

  async function onRefresh() {
    try {
      setStatus("Refreshing providers + recomputing...");
      await refreshAll("today");
      await load();
    } catch (err) {
      setStatus(`Error: ${(err as Error).message}`);
    }
  }

  async function onFeedback(rating: -1 | 0 | 1) {
    try {
      setStatus("Saving feedback...");
      await postFeedback({ rating, note: feedbackNote, day: "latest" });
      setStatus("Feedback saved");
    } catch (err) {
      setStatus(`Error: ${(err as Error).message}`);
    }
  }

  async function onSettingsSave(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!settings) {
      return;
    }
    try {
      setStatus("Saving settings...");
      const payload: Partial<Settings> = {
        ...settings,
        preferred_calendars_json: calendarInput.split(",").map((s) => s.trim()).filter(Boolean)
      };
      const updated = await updateSettings(payload);
      setSettings(updated);
      setStatus("Settings saved");
    } catch (err) {
      setStatus(`Error: ${(err as Error).message}`);
    }
  }

  async function onLogin(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    try {
      setStatus("Signing in...");
      await login(password);
      setPassword("");
      await load();
      setStatus("Authenticated");
    } catch (err) {
      setStatus(`Login failed: ${(err as Error).message}`);
    }
  }

  async function onLogout() {
    await logout();
    setAuthenticated(false);
    setRecommendation(null);
    setSettings(null);
    setIntegrations(null);
    setStatus("Signed out");
  }

  if (!authenticated) {
    return (
      <main className="shell">
        <header className="hero">
          <p className="eyebrow">TrainPilot</p>
          <h1>Secure Access</h1>
          <p className="sub">Enter your web password to access recommendations and settings.</p>
        </header>
        <section className="panel authPanel">
          <form onSubmit={onLogin} className="settingsForm">
            <label>
              Web Password
              <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} />
            </label>
            <button type="submit">Sign In</button>
          </form>
          <p className="status">{status}</p>
        </section>
      </main>
    );
  }

  return (
    <main className="shell">
      <header className="hero">
        <p className="eyebrow">TrainPilot</p>
        <h1>Daily Training Intelligence</h1>
        <p className="sub">Actionable workout recommendations tuned by Strava, calendar constraints, and Seattle weather.</p>
        <div className="heroActions">
          <button onClick={onRefresh}>Refresh Today</button>
          <button onClick={onLogout}>Sign Out</button>
          <span className="status">{status}</span>
        </div>
      </header>

      <div className="grid">
        <Panel title="Today">
          <div className="metric">
            <span>Recommended Session</span>
            <strong>{sessionLabel}</strong>
          </div>
          <div className="metric">
            <span>Primary Window</span>
            <strong>{formatWindow(recommendation?.primary_window_start ?? null, recommendation?.primary_window_end ?? null)}</strong>
          </div>
          <div className="metric">
            <span>Secondary Window</span>
            <strong>{formatWindow(recommendation?.secondary_window_start ?? null, recommendation?.secondary_window_end ?? null)}</strong>
          </div>
          <div className="metric">
            <span>Weather Note</span>
            <strong>{recommendation?.weather_note || "N/A"}</strong>
          </div>
          <div className="block">
            <h3>Reasoning</h3>
            <ul>
              {(recommendation?.reasoning_bullets || []).map((r) => (
                <li key={r}>{r}</li>
              ))}
            </ul>
          </div>
        </Panel>

        <Panel title="Feedback">
          <p>Tell TrainPilot how useful this recommendation was.</p>
          <textarea
            value={feedbackNote}
            onChange={(e) => setFeedbackNote(e.target.value)}
            placeholder="Optional note"
            rows={4}
          />
          <div className="rowButtons">
            <button onClick={() => onFeedback(1)}>Helpful</button>
            <button onClick={() => onFeedback(0)}>Neutral</button>
            <button className="danger" onClick={() => onFeedback(-1)}>Not Helpful</button>
          </div>
        </Panel>

        <Panel title="Integrations">
          <div className="metric">
            <span>Google Calendar</span>
            <strong>{integrations?.google_connected ? "Connected" : "Not connected"}</strong>
          </div>
          <div className="metric">
            <span>Strava</span>
            <strong>{integrations?.strava_connected ? "Connected" : "Not connected"}</strong>
          </div>
        </Panel>

        <Panel title="Settings">
          {settings ? (
            <form onSubmit={onSettingsSave} className="settingsForm">
              <label>
                Timezone
                <input
                  value={settings.timezone}
                  onChange={(e) => setSettings({ ...settings, timezone: e.target.value })}
                />
              </label>
              <label>
                Day Start
                <input
                  value={settings.day_start_local}
                  onChange={(e) => setSettings({ ...settings, day_start_local: e.target.value })}
                />
              </label>
              <label>
                Day End
                <input
                  value={settings.day_end_local}
                  onChange={(e) => setSettings({ ...settings, day_end_local: e.target.value })}
                />
              </label>
              <label>
                Min Workout Minutes
                <input
                  type="number"
                  value={settings.min_workout_minutes}
                  onChange={(e) => setSettings({ ...settings, min_workout_minutes: Number(e.target.value) })}
                />
              </label>
              <label>
                Buffer Minutes
                <input
                  type="number"
                  value={settings.buffer_minutes}
                  onChange={(e) => setSettings({ ...settings, buffer_minutes: Number(e.target.value) })}
                />
              </label>
              <label>
                Preferred Calendars (comma-separated)
                <input value={calendarInput} onChange={(e) => setCalendarInput(e.target.value)} />
              </label>
              <button type="submit">Save Settings</button>
            </form>
          ) : (
            <p>Loading settings...</p>
          )}
        </Panel>
      </div>
    </main>
  );
}
