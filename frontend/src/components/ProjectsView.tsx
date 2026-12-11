"use client";

import React, { useState } from "react";
import { Clapperboard, Download, RefreshCw, Trash2 } from "lucide-react";
import { apiFetch, mediaUrl } from "@/lib/api";
import { NavSection, Project } from "@/lib/types";

interface ProjectsViewProps {
  projects: Project[];
  onRefresh: () => Promise<void>;
  onNavigate: (section: NavSection, projectId?: string) => void;
}

export function ProjectsView({ projects, onRefresh, onNavigate }: ProjectsViewProps) {
  const [filter, setFilter] = useState("all");

  const filtered = projects.filter((p) => (filter === "all" ? true : p.status === filter));

  async function handleRetry(id: string) {
    await apiFetch(`/api/projects/${id}/retry`, { method: "POST" });
    await onRefresh();
  }

  async function handleDelete(id: string) {
    await apiFetch(`/api/projects/${id}`, { method: "DELETE" });
    await onRefresh();
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-white">My Video Projects</h2>
          <p className="text-xs text-slate-400">All generated videos, active jobs, and recoverable failures.</p>
        </div>
        <div className="flex gap-1.5">
          {["all", "completed", "running", "queued", "failed"].map((st) => (
            <button
              key={st}
              onClick={() => setFilter(st)}
              className={`px-3 py-1.5 rounded-xl text-xs font-semibold capitalize ${
                filter === st ? "bg-violet-600 text-white" : "bg-slate-900 text-slate-400"
              }`}
            >
              {st}
            </button>
          ))}
        </div>
      </div>

      {filtered.length === 0 ? (
        <div className="glass-panel rounded-2xl p-12 text-center text-slate-500 text-sm">
          No projects match this filter.
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {filtered.map((p) => (
            <div key={p.id} className="glass-panel rounded-2xl p-4 flex flex-col justify-between gap-3">
              <div>
                {p.status === "completed" && p.video_path ? (
                  <video
                    controls
                    className="w-full h-44 rounded-xl bg-black object-cover mb-3 border border-slate-800"
                    src={mediaUrl(`/api/projects/${p.id}/video`)}
                  />
                ) : (
                  <div className="w-full h-44 rounded-xl bg-slate-950/90 border border-slate-800 mb-3 flex flex-col items-center justify-center p-4 text-center">
                    <span className="text-xs font-bold text-violet-300 uppercase">{p.current_stage}</span>
                    <span className="text-lg font-mono font-bold text-white mt-1">{p.progress}%</span>
                    {p.error_message && (
                      <p className="text-[11px] text-rose-400 mt-2 line-clamp-2">{p.error_message}</p>
                    )}
                  </div>
                )}

                <h3 className="text-sm font-bold text-white truncate">{p.title}</h3>
                <p className="text-xs text-slate-400 mt-0.5">
                  {p.aspect_ratio} • {p.genre} • {p.duration_sec}s • {p.scene_count} scenes
                </p>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-800">
                <div className="flex gap-1.5">
                  <button
                    onClick={() => onNavigate("editor", p.id)}
                    className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-white flex items-center gap-1"
                  >
                    <Clapperboard className="w-3.5 h-3.5" /> Editor
                  </button>
                  {p.status === "completed" && (
                    <a
                      href={mediaUrl(`/api/projects/${p.id}/video?download=true`)}
                      className="px-3 py-1.5 rounded-lg bg-violet-600 hover:bg-violet-500 text-xs font-semibold text-white flex items-center gap-1"
                    >
                      <Download className="w-3.5 h-3.5" /> MP4
                    </a>
                  )}
                  {p.status === "failed" && (
                    <button
                      onClick={() => handleRetry(p.id)}
                      className="px-3 py-1.5 rounded-lg bg-amber-600 hover:bg-amber-500 text-xs font-semibold text-white flex items-center gap-1"
                    >
                      <RefreshCw className="w-3.5 h-3.5" /> Retry
                    </button>
                  )}
                </div>

                <button
                  onClick={() => handleDelete(p.id)}
                  className="p-1.5 rounded-lg text-slate-400 hover:text-rose-400 hover:bg-rose-500/10"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
