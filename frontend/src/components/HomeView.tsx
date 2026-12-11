"use client";

import React, { useState } from "react";
import { motion } from "framer-motion";
import {
  AlertTriangle,
  CheckCircle2,
  Clapperboard,
  Film,
  Loader2,
  Play,
  Sparkles,
  Wand2,
} from "lucide-react";
import { mediaUrl } from "@/lib/api";
import { NavSection, Project, TemplateItem } from "@/lib/types";

interface HomeViewProps {
  projects: Project[];
  templates: TemplateItem[];
  onQuickGenerate: (prompt: string, aspectRatio: "9:16" | "16:9" | "1:1") => Promise<Project | null>;
  onNavigate: (section: NavSection, projectId?: string) => void;
  onApprovePaid: (projectId: string) => Promise<void>;
}

const EXAMPLE_PROMPTS = [
  "Make a 60-second Roblox Brookhaven funny story.",
  "Create a Roblox horror story with unexpected twists.",
  "Generate a Roblox story about a player becoming a millionaire.",
  "Make a Roblox news-style video.",
  "Create a Roblox gameplay video with commentary.",
  "Create a 10-minute Roblox cinematic story.",
];

const PIPELINE_STAGES = [
  { id: "script_generation", label: "Script generation" },
  { id: "scene_planning", label: "Scene planning" },
  { id: "visual_generation", label: "Visual generation" },
  { id: "voice_generation", label: "Voice generation" },
  { id: "video_assembly", label: "Video assembly" },
  { id: "final_rendering", label: "Final rendering" },
];

export function HomeView({
  projects,
  templates,
  onQuickGenerate,
  onNavigate,
  onApprovePaid,
}: HomeViewProps) {
  const [prompt, setPrompt] = useState("");
  const [aspectRatio, setAspectRatio] = useState<"9:16" | "16:9" | "1:1">("9:16");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [trackedProjectId, setTrackedProjectId] = useState<string | null>(null);

  const trackedProject =
    projects.find((p) => p.id === trackedProjectId) ||
    projects.find((p) => p.status === "running" || p.status === "queued" || p.status === "awaiting_approval") ||
    projects[0] ||
    null;

  async function handleGenerate(e: React.FormEvent) {
    e.preventDefault();
    if (!prompt.trim()) return;
    setError("");
    setSubmitting(true);
    try {
      const proj = await onQuickGenerate(prompt.trim(), aspectRatio);
      if (proj) setTrackedProjectId(proj.id);
      setPrompt("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start video generation");
    } finally {
      setSubmitting(false);
    }
  }

  const stageIndex = (stage: string) => {
    if (stage === "completed") return PIPELINE_STAGES.length;
    const idx = PIPELINE_STAGES.findIndex((s) => s.id === stage);
    return idx >= 0 ? idx : 0;
  };

  return (
    <div className="space-y-6">
      {/* Hero Prompt Box */}
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        className="glass-panel rounded-3xl p-6 sm:p-8 border border-violet-500/25 shadow-2xl shadow-violet-950/30"
      >
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div>
            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-violet-500/15 text-violet-300 border border-violet-500/30 mb-2">
              <Sparkles className="w-3.5 h-3.5" /> End-to-End Autonomous Production
            </span>
            <h2 className="text-2xl sm:text-3xl font-bold text-white tracking-tight">
              Turn any Roblox idea into a finished, narrated video
            </h2>
          </div>
          <div className="flex items-center gap-1.5 bg-slate-900/80 p-1 rounded-xl border border-slate-700/70">
            {(["9:16", "16:9", "1:1"] as const).map((ar) => (
              <button
                key={ar}
                type="button"
                onClick={() => setAspectRatio(ar)}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
                  aspectRatio === ar
                    ? "bg-violet-600 text-white"
                    : "text-slate-400 hover:text-white"
                }`}
              >
                {ar}
              </button>
            ))}
          </div>
        </div>

        <form onSubmit={handleGenerate} className="space-y-4">
          <textarea
            rows={3}
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="Describe your Roblox video idea... e.g. 'Make a 60-second Roblox Brookhaven funny story where Noob accidentally buys the mayor's secret mansion'"
            className="w-full rounded-2xl bg-slate-950/80 border border-slate-700/80 p-4 text-sm sm:text-base text-white placeholder-slate-500 focus:outline-none focus:border-violet-500 resize-none"
          />

          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap gap-2">
              {EXAMPLE_PROMPTS.map((ex) => (
                <button
                  key={ex}
                  type="button"
                  onClick={() => setPrompt(ex)}
                  className="text-xs px-3 py-1.5 rounded-full bg-slate-800/80 hover:bg-violet-500/20 border border-slate-700 hover:border-violet-400/50 text-slate-300 transition"
                >
                  {ex}
                </button>
              ))}
            </div>

            <button
              type="submit"
              disabled={submitting || !prompt.trim()}
              className="px-6 py-3.5 rounded-2xl bg-gradient-to-r from-violet-600 via-purple-600 to-blue-600 hover:from-violet-500 hover:to-blue-500 text-white font-bold text-sm shadow-lg shadow-violet-600/30 flex items-center gap-2 disabled:opacity-50 transition shrink-0"
            >
              {submitting ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Wand2 className="w-4 h-4" />
              )}
              Generate My Video
            </button>
          </div>
          {error && (
            <p className="text-xs text-rose-400 bg-rose-500/10 border border-rose-500/30 rounded-xl px-3 py-2">
              {error}
            </p>
          )}
        </form>
      </motion.div>

      {/* Live Generation Progress Tracker */}
      {trackedProject && (
        <div className="glass-panel rounded-2xl p-6 border border-blue-500/20">
          <div className="flex flex-wrap items-center justify-between gap-4 mb-5">
            <div>
              <p className="text-xs uppercase tracking-wider text-blue-300 font-semibold">
                Live Production Pipeline
              </p>
              <h3 className="text-lg font-bold text-white">{trackedProject.title}</h3>
              <p className="text-xs text-slate-400 mt-0.5">
                {trackedProject.render_logs?.[trackedProject.render_logs.length - 1]?.message ||
                  `Status: ${trackedProject.status}`}
              </p>
            </div>
            <div className="flex items-center gap-3">
              <span className="text-sm font-mono font-bold text-violet-300">
                {trackedProject.progress}%
              </span>
              {trackedProject.status === "completed" && (
                <button
                  onClick={() => onNavigate("editor", trackedProject.id)}
                  className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-semibold flex items-center gap-1.5"
                >
                  <Clapperboard className="w-3.5 h-3.5" /> Open in Editor
                </button>
              )}
              {trackedProject.status === "awaiting_approval" && (
                <button
                  onClick={() => onApprovePaid(trackedProject.id)}
                  className="px-4 py-2 rounded-xl bg-amber-600 hover:bg-amber-500 text-white text-xs font-semibold"
                >
                  Approve Paid Providers & Run
                </button>
              )}
            </div>
          </div>

          <div className="w-full h-2 rounded-full bg-slate-800 overflow-hidden mb-5">
            <div
              className="h-full bg-gradient-to-r from-violet-500 to-blue-500 transition-all duration-500"
              style={{ width: `${trackedProject.progress}%` }}
            />
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5">
            {PIPELINE_STAGES.map((st, idx) => {
              const curIdx = stageIndex(trackedProject.current_stage);
              const done = trackedProject.status === "completed" || idx < curIdx;
              const active =
                (trackedProject.status === "running" || trackedProject.status === "queued") &&
                idx === curIdx;
              const failed = trackedProject.status === "failed" && idx === curIdx;
              return (
                <div
                  key={st.id}
                  className={`rounded-xl p-3 border text-xs flex items-center gap-2 ${
                    done
                      ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-300"
                      : active
                      ? "bg-violet-500/15 border-violet-400/50 text-white"
                      : failed
                      ? "bg-rose-500/10 border-rose-500/40 text-rose-300"
                      : "bg-slate-900/60 border-slate-800 text-slate-500"
                  }`}
                >
                  {done ? (
                    <CheckCircle2 className="w-4 h-4 shrink-0 text-emerald-400" />
                  ) : active ? (
                    <Loader2 className="w-4 h-4 shrink-0 animate-spin text-violet-400" />
                  ) : failed ? (
                    <AlertTriangle className="w-4 h-4 shrink-0 text-rose-400" />
                  ) : (
                    <span className="w-4 h-4 rounded-full border border-slate-700 shrink-0 text-[10px] flex items-center justify-center">
                      {idx + 1}
                    </span>
                  )}
                  <span className="font-medium leading-tight">{st.label}</span>
                </div>
              );
            })}
          </div>

          {trackedProject.status === "failed" && trackedProject.error_message && (
            <p className="mt-4 text-xs text-rose-300 bg-rose-500/10 border border-rose-500/30 rounded-xl p-3">
              Production Error: {trackedProject.error_message}
            </p>
          )}

          {trackedProject.status === "completed" && trackedProject.video_path && (
            <div className="mt-5 grid grid-cols-1 lg:grid-cols-2 gap-4 items-center">
              <video
                key={trackedProject.video_path}
                controls
                className="w-full max-h-80 rounded-2xl bg-black border border-slate-800"
                src={mediaUrl(`/api/projects/${trackedProject.id}/video`)}
              />
              <div className="space-y-3">
                <p className="text-sm text-slate-300">
                  Finished video duration:{" "}
                  <span className="font-semibold text-white">{trackedProject.duration_sec}s</span> •
                  Format:{" "}
                  <span className="font-semibold text-white">{trackedProject.aspect_ratio}</span>
                </p>
                <div className="flex flex-wrap gap-2">
                  <a
                    href={mediaUrl(`/api/projects/${trackedProject.id}/video?download=true`)}
                    className="px-4 py-2 rounded-xl bg-violet-600 hover:bg-violet-500 text-white text-xs font-semibold flex items-center gap-1.5"
                  >
                    <Play className="w-3.5 h-3.5" /> Download MP4
                  </a>
                  <a
                    href={mediaUrl(`/api/projects/${trackedProject.id}/srt`)}
                    className="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold"
                  >
                    Download SRT Captions
                  </a>
                  <button
                    onClick={() => onNavigate("editor", trackedProject.id)}
                    className="px-4 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold"
                  >
                    Edit Timeline & Re-export
                  </button>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Templates & Recent Projects */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="glass-panel rounded-2xl p-5">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-bold text-white uppercase tracking-wider">
              Roblox Production Templates
            </h3>
            <button
              onClick={() => onNavigate("create")}
              className="text-xs text-violet-300 hover:text-violet-200"
            >
              Advanced Studio →
            </button>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {templates.slice(0, 6).map((tpl) => (
              <button
                key={tpl.id}
                onClick={() => {
                  setPrompt(tpl.prompt_template);
                  setAspectRatio(tpl.default_aspect_ratio);
                }}
                className="text-left p-3.5 rounded-xl bg-slate-900/70 hover:bg-slate-800/90 border border-slate-800 hover:border-violet-500/40 transition"
              >
                <div className="flex items-center justify-between mb-1">
                  <span className="text-xs font-bold text-white">{tpl.name}</span>
                  <span className="text-[10px] px-2 py-0.5 rounded-full bg-violet-500/20 text-violet-300">
                    {tpl.default_aspect_ratio}
                  </span>
                </div>
                <p className="text-[11px] text-slate-400 line-clamp-2">{tpl.description}</p>
              </button>
            ))}
          </div>
        </div>

        <div className="glass-panel rounded-2xl p-5">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-bold text-white uppercase tracking-wider">
              Recent Studio Videos
            </h3>
            <button
              onClick={() => onNavigate("projects")}
              className="text-xs text-blue-300 hover:text-blue-200"
            >
              View All ({projects.length}) →
            </button>
          </div>
          {projects.length === 0 ? (
            <div className="py-10 text-center text-slate-500 text-sm">
              No videos yet. Enter an idea above and click &ldquo;Generate My Video&rdquo;!
            </div>
          ) : (
            <div className="space-y-2.5">
              {projects.slice(0, 5).map((p) => (
                <div
                  key={p.id}
                  className="flex items-center justify-between gap-3 p-3 rounded-xl bg-slate-900/70 border border-slate-800"
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <div className="w-10 h-10 rounded-lg bg-violet-500/20 flex items-center justify-center shrink-0">
                      <Film className="w-4 h-4 text-violet-300" />
                    </div>
                    <div className="min-w-0">
                      <p className="text-xs font-semibold text-white truncate">{p.title}</p>
                      <p className="text-[11px] text-slate-400">
                        {p.aspect_ratio} • {p.genre} • {p.duration_sec}s
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <span
                      className={`text-[10px] font-semibold px-2 py-0.5 rounded-full ${
                        p.status === "completed"
                          ? "bg-emerald-500/20 text-emerald-300"
                          : p.status === "failed"
                          ? "bg-rose-500/20 text-rose-300"
                          : "bg-blue-500/20 text-blue-300"
                      }`}
                    >
                      {p.status}
                    </span>
                    <button
                      onClick={() => onNavigate("editor", p.id)}
                      className="text-xs px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200"
                    >
                      Edit
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
