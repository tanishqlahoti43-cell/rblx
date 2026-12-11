"use client";

import React, { useState } from "react";
import { Bot, CheckCircle2, Loader2, ShieldAlert } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { AgentRun, JobItem, NavSection, ProviderInfo } from "@/lib/types";

interface AutonomousAgentViewProps {
  runs: AgentRun[];
  jobs: JobItem[];
  providers: ProviderInfo[];
  onRefresh: () => Promise<void>;
  onNavigate: (section: NavSection, projectId?: string) => void;
}

export function AutonomousAgentView({
  runs,
  jobs,
  providers,
  onRefresh,
  onNavigate,
}: AutonomousAgentViewProps) {
  const [instruction, setInstruction] = useState("");
  const [mode, setMode] = useState<"single" | "batch">("batch");
  const [topicsText, setTopicsText] = useState(
    "Brookhaven Noob buys a haunted mansion\n3 AM Roblox horror twist in downtown bank\nZero to Millionaire obby speedrun commentary"
  );
  const [aspectRatio, setAspectRatio] = useState<"9:16" | "16:9" | "1:1">("9:16");
  const [llmProvider, setLlmProvider] = useState("local_story_engine");
  const [visualProvider, setVisualProvider] = useState("local_roblox_25d");
  const [ttsProvider, setTtsProvider] = useState("edge_tts");
  const [loading, setLoading] = useState(false);

  async function handleLaunch(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    try {
      const topics =
        mode === "batch"
          ? topicsText
              .split("\n")
              .map((s) => s.trim())
              .filter(Boolean)
          : [];
      await apiFetch<AgentRun>("/api/agent/runs", {
        method: "POST",
        body: JSON.stringify({
          instruction: instruction.trim() || "Produce autonomous Roblox videos from topic queue",
          mode,
          topics,
          aspect_ratio: aspectRatio,
          llm_provider: llmProvider,
          visual_provider: visualProvider,
          tts_provider: ttsProvider,
          paid_approved: false,
        }),
      });
      await onRefresh();
    } finally {
      setLoading(false);
    }
  }

  async function handleApprove(runId: string) {
    await apiFetch(`/api/agent/runs/${runId}/approve`, { method: "POST" });
    await onRefresh();
  }

  return (
    <div className="space-y-6">
      <div className="glass-panel rounded-3xl p-6">
        <div className="flex items-center gap-3 mb-4">
          <div className="w-10 h-10 rounded-xl bg-violet-600/30 border border-violet-400/40 flex items-center justify-center">
            <Bot className="w-5 h-5 text-violet-300" />
          </div>
          <div>
            <h2 className="text-2xl font-bold text-white">Autonomous Production Agent</h2>
            <p className="text-xs text-slate-400">
              Independently plans scripts, scenes, visuals, voiceovers, retries failed steps, and pauses for permission before paid APIs.
            </p>
          </div>
        </div>

        <form onSubmit={handleLaunch} className="space-y-4">
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setMode("single")}
              className={`px-4 py-2 rounded-xl text-xs font-semibold ${
                mode === "single" ? "bg-violet-600 text-white" : "bg-slate-900 text-slate-400"
              }`}
            >
              Single Goal Mode
            </button>
            <button
              type="button"
              onClick={() => setMode("batch")}
              className={`px-4 py-2 rounded-xl text-xs font-semibold ${
                mode === "batch" ? "bg-violet-600 text-white" : "bg-slate-900 text-slate-400"
              }`}
            >
              Autonomous Batch Production (Multi-Topic Queue)
            </button>
          </div>

          <input
            type="text"
            value={instruction}
            onChange={(e) => setInstruction(e.target.value)}
            placeholder="Natural-language instruction for the agent..."
            className="w-full px-4 py-2.5 rounded-xl bg-slate-950/80 border border-slate-700 text-sm text-white"
          />

          {mode === "batch" && (
            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1.5">
                Batch Topic Queue (one video topic per line)
              </label>
              <textarea
                rows={4}
                value={topicsText}
                onChange={(e) => setTopicsText(e.target.value)}
                className="w-full px-4 py-3 rounded-xl bg-slate-950/80 border border-slate-700 text-xs text-white font-mono"
              />
            </div>
          )}

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <select
              value={aspectRatio}
              onChange={(e) => setAspectRatio(e.target.value as "9:16" | "16:9" | "1:1")}
              className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
            >
              <option value="9:16">9:16 Shorts</option>
              <option value="16:9">16:9 Landscape</option>
              <option value="1:1">1:1 Square</option>
            </select>
            <select
              value={llmProvider}
              onChange={(e) => setLlmProvider(e.target.value)}
              className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
            >
              {providers
                .filter((p) => p.category === "llm")
                .map((p) => (
                  <option key={p.id} value={p.id}>
                    LLM: {p.name}
                  </option>
                ))}
            </select>
            <select
              value={visualProvider}
              onChange={(e) => setVisualProvider(e.target.value)}
              className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
            >
              {providers
                .filter((p) => p.category === "visual")
                .map((p) => (
                  <option key={p.id} value={p.id}>
                    Visual: {p.name}
                  </option>
                ))}
            </select>
            <select
              value={ttsProvider}
              onChange={(e) => setTtsProvider(e.target.value)}
              className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
            >
              {providers
                .filter((p) => p.category === "tts")
                .map((p) => (
                  <option key={p.id} value={p.id}>
                    Voice: {p.name}
                  </option>
                ))}
            </select>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="px-6 py-3 rounded-xl bg-gradient-to-r from-violet-600 to-blue-600 text-white text-xs font-bold flex items-center gap-2"
          >
            {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Bot className="w-4 h-4" />}
            Launch Autonomous Agent
          </button>
        </form>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="glass-panel rounded-2xl p-5 space-y-3">
          <h3 className="text-sm font-bold text-white uppercase tracking-wider">Agent Execution History</h3>
          {runs.length === 0 ? (
            <p className="text-xs text-slate-500">No agent runs yet.</p>
          ) : (
            runs.map((run) => (
              <div key={run.id} className="p-4 rounded-xl bg-slate-900/70 border border-slate-800 space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <p className="text-xs font-bold text-white truncate">{run.instruction}</p>
                  <span
                    className={`text-[10px] px-2 py-0.5 rounded-full font-semibold ${
                      run.status === "completed"
                        ? "bg-emerald-500/20 text-emerald-300"
                        : run.status === "awaiting_approval"
                        ? "bg-amber-500/20 text-amber-300"
                        : run.status === "failed"
                        ? "bg-rose-500/20 text-rose-300"
                        : "bg-blue-500/20 text-blue-300"
                    }`}
                  >
                    {run.status}
                  </span>
                </div>

                {run.requires_paid_approval && (
                  <div className="p-3 rounded-xl bg-amber-500/10 border border-amber-500/30 flex items-center justify-between gap-2">
                    <span className="text-xs text-amber-200 flex items-center gap-1.5">
                      <ShieldAlert className="w-4 h-4 shrink-0" />
                      Approval required for paid provider(s): {run.paid_services_requested.join(", ")}
                    </span>
                    <button
                      onClick={() => handleApprove(run.id)}
                      className="px-3 py-1.5 rounded-lg bg-amber-600 hover:bg-amber-500 text-white text-xs font-bold shrink-0"
                    >
                      Approve & Run
                    </button>
                  </div>
                )}

                <div className="space-y-1 max-h-40 overflow-y-auto">
                  {run.trace_json.map((t, idx) => (
                    <div key={idx} className="text-[11px] text-slate-300 flex items-start gap-1.5">
                      <CheckCircle2 className="w-3 h-3 text-violet-400 shrink-0 mt-0.5" />
                      <span>
                        <strong className="text-white">{t.step}:</strong> {t.detail}
                      </span>
                    </div>
                  ))}
                </div>

                {run.created_project_ids.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {run.created_project_ids.map((pid) => (
                      <button
                        key={pid}
                        onClick={() => onNavigate("editor", pid)}
                        className="text-[10px] px-2.5 py-1 rounded-lg bg-violet-500/20 text-violet-200 hover:bg-violet-500/30"
                      >
                        Project {pid.slice(0, 8)} →
                      </button>
                    ))}
                  </div>
                )}
              </div>
            ))
          )}
        </div>

        <div className="glass-panel rounded-2xl p-5 space-y-3">
          <h3 className="text-sm font-bold text-white uppercase tracking-wider">Background Job Queue</h3>
          <div className="space-y-2 max-h-[480px] overflow-y-auto">
            {jobs.map((j) => (
              <div key={j.id} className="p-3 rounded-xl bg-slate-900/70 border border-slate-800 text-xs flex items-center justify-between gap-3">
                <div className="min-w-0">
                  <p className="font-semibold text-white">
                    {j.job_type} • {j.project_id ? j.project_id.slice(0, 8) : j.id.slice(0, 8)}
                  </p>
                  <p className="text-[11px] text-slate-400">
                    Attempts: {j.attempts}/{j.max_attempts}
                    {j.error_message ? ` • ${j.error_message}` : ""}
                  </p>
                </div>
                <span className="text-[10px] px-2 py-0.5 rounded-full bg-slate-800 text-slate-200">
                  {j.status}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
