"use client";

import React, { useState } from "react";
import { Loader2, RefreshCw, Sparkles, Video } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { NavSection, Project, ProviderInfo, ScriptItem, UserSettingsData } from "@/lib/types";

interface ScriptGeneratorViewProps {
  scripts: ScriptItem[];
  providers: ProviderInfo[];
  settings: UserSettingsData | null;
  onScriptsCreated: (items: ScriptItem[]) => void;
  onScriptUpdated: (item: ScriptItem) => void;
  onProjectCreated: (proj: Project) => void;
  onNavigate: (section: NavSection, projectId?: string) => void;
  onSettingsUpdated: () => Promise<void>;
}

export function ScriptGeneratorView({
  scripts,
  providers,
  settings,
  onScriptsCreated,
  onScriptUpdated,
  onProjectCreated,
  onNavigate,
  onSettingsUpdated,
}: ScriptGeneratorViewProps) {
  const [prompt, setPrompt] = useState("");
  const [genre, setGenre] = useState("");
  const [formatType, setFormatType] = useState("shorts");
  const [durationSec, setDurationSec] = useState(60);
  const [batchCount, setBatchCount] = useState(1);
  const [llmProvider, setLlmProvider] = useState("local_story_engine");
  const [selectedId, setSelectedId] = useState<string | null>(scripts[0]?.id || null);
  const [loading, setLoading] = useState(false);
  const [transforming, setTransforming] = useState(false);
  const [error, setError] = useState("");
  const [autoTopic, setAutoTopic] = useState(settings?.autonomous_script_topic || "Roblox Brookhaven viral stories");

  const activeScript = scripts.find((s) => s.id === selectedId) || scripts[0] || null;
  const llmProviders = providers.filter((p) => p.category === "llm");

  async function handleGenerate(e: React.FormEvent) {
    e.preventDefault();
    if (!prompt.trim()) return;
    setError("");
    setLoading(true);
    try {
      const res = await apiFetch<{ count: number; scripts: ScriptItem[] }>("/api/scripts/generate", {
        method: "POST",
        body: JSON.stringify({
          prompt: prompt.trim(),
          genre: genre || undefined,
          format_type: formatType,
          target_duration_sec: durationSec,
          llm_provider: llmProvider,
          batch_count: batchCount,
          save_to_library: true,
        }),
      });
      onScriptsCreated(res.scripts);
      if (res.scripts[0]) setSelectedId(res.scripts[0].id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Script generation failed");
    } finally {
      setLoading(false);
    }
  }

  async function handleTransform(action: "regenerate" | "expand" | "shorten" | "rewrite") {
    if (!activeScript) return;
    setTransforming(true);
    setError("");
    try {
      const updated = await apiFetch<ScriptItem>(`/api/scripts/${activeScript.id}/transform`, {
        method: "POST",
        body: JSON.stringify({ action, llm_provider: llmProvider }),
      });
      onScriptUpdated(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Script transform failed");
    } finally {
      setTransforming(false);
    }
  }

  async function handleSaveText(fullText: string, title: string) {
    if (!activeScript) return;
    const updated = await apiFetch<ScriptItem>(`/api/scripts/${activeScript.id}`, {
      method: "PATCH",
      body: JSON.stringify({ full_text: fullText, title }),
    });
    onScriptUpdated(updated);
  }

  async function handleTurnIntoVideo() {
    if (!activeScript) return;
    const proj = await apiFetch<Project>("/api/projects", {
      method: "POST",
      body: JSON.stringify({
        prompt: activeScript.prompt,
        title: activeScript.title,
        script_id: activeScript.id,
        genre: activeScript.genre,
        style: activeScript.format_type,
        aspect_ratio: activeScript.format_type === "cinematic" ? "16:9" : "9:16",
      }),
    });
    onProjectCreated(proj);
    onNavigate("home", proj.id);
  }

  async function toggleAutonomousMode() {
    const nextVal = !settings?.autonomous_script_enabled;
    await apiFetch("/api/settings", {
      method: "PATCH",
      body: JSON.stringify({
        autonomous_script_enabled: nextVal,
        autonomous_script_topic: autoTopic,
      }),
    });
    await onSettingsUpdated();
  }

  return (
    <div className="space-y-6">
      <div className="glass-panel rounded-3xl p-6">
        <div className="flex flex-wrap items-center justify-between gap-4 mb-4">
          <div>
            <h2 className="text-2xl font-bold text-white">AI Script Generator</h2>
            <p className="text-xs text-slate-400">
              Generate complete multi-character scripts, 3-second hooks, plot twists, SEO tags, or batch 100 Shorts ideas.
            </p>
          </div>

          <div className="flex items-center gap-2 bg-slate-900/80 border border-slate-700/80 rounded-2xl px-3.5 py-2">
            <input
              type="text"
              value={autoTopic}
              onChange={(e) => setAutoTopic(e.target.value)}
              placeholder="Autonomous topic..."
              className="bg-transparent text-xs text-white focus:outline-none w-44"
            />
            <button
              onClick={toggleAutonomousMode}
              className={`px-3 py-1.5 rounded-xl text-xs font-semibold transition ${
                settings?.autonomous_script_enabled
                  ? "bg-emerald-600 text-white"
                  : "bg-slate-800 text-slate-300 hover:bg-slate-700"
              }`}
            >
              {settings?.autonomous_script_enabled ? "Auto-Generator: ON" : "Auto-Generator: OFF"}
            </button>
          </div>
        </div>

        <form onSubmit={handleGenerate} className="space-y-4">
          <textarea
            rows={2}
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="e.g. Generate 100 different Roblox Shorts ideas about Brookhaven secrets, OR write a 10-minute cinematic story..."
            className="w-full rounded-2xl bg-slate-950/80 border border-slate-700 p-3.5 text-sm text-white"
          />

          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
            <select
              value={genre}
              onChange={(e) => setGenre(e.target.value)}
              className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
            >
              <option value="">Auto-detect Genre</option>
              <option value="funny">Funny</option>
              <option value="horror">Horror</option>
              <option value="dramatic">Dramatic / Millionaire</option>
              <option value="mystery">Mystery</option>
              <option value="action">Action</option>
              <option value="emotional">Emotional</option>
              <option value="news">Roblox News</option>
              <option value="gameplay">Gameplay</option>
            </select>

            <select
              value={formatType}
              onChange={(e) => setFormatType(e.target.value)}
              className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
            >
              <option value="shorts">YouTube Shorts</option>
              <option value="cinematic">Long-Form / Cinematic</option>
              <option value="news">News Broadcast</option>
              <option value="gameplay">Gameplay Commentary</option>
            </select>

            <input
              type="number"
              min={15}
              max={1200}
              value={durationSec}
              onChange={(e) => setDurationSec(Number(e.target.value))}
              title="Target duration (seconds)"
              className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
            />

            <select
              value={batchCount}
              onChange={(e) => setBatchCount(Number(e.target.value))}
              className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
            >
              <option value={1}>1 Complete Script</option>
              <option value={5}>5 Shorts Ideas & Scripts</option>
              <option value={20}>20 Shorts Ideas & Scripts</option>
              <option value={100}>100 Shorts Ideas & Scripts</option>
            </select>

            <select
              value={llmProvider}
              onChange={(e) => setLlmProvider(e.target.value)}
              className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
            >
              {llmProviders.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <button
              type="submit"
              disabled={loading || !prompt.trim()}
              className="px-5 py-2.5 rounded-xl bg-gradient-to-r from-violet-600 to-blue-600 text-white text-xs font-bold flex items-center gap-2 disabled:opacity-50"
            >
              {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
              Generate Script{batchCount > 1 ? `s (${batchCount})` : ""}
            </button>
            <button
              type="button"
              onClick={() => {
                setPrompt("Viral Roblox Brookhaven & Obby stories");
                setBatchCount(100);
              }}
              className="px-3 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs text-violet-300"
            >
              Preset: 100 Roblox Shorts Ideas
            </button>
          </div>

          {error && <p className="text-xs text-rose-400">{error}</p>}
        </form>
      </div>

      {/* Script Inspector & Editor */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="glass-panel rounded-2xl p-4 max-h-[600px] overflow-y-auto space-y-2">
          <p className="text-xs font-bold text-slate-400 uppercase px-1 mb-2">
            Generated Scripts ({scripts.length})
          </p>
          {scripts.map((s) => (
            <button
              key={s.id}
              onClick={() => setSelectedId(s.id)}
              className={`w-full text-left p-3 rounded-xl border transition ${
                activeScript?.id === s.id
                  ? "bg-violet-600/20 border-violet-500/50 text-white"
                  : "bg-slate-900/60 border-slate-800 text-slate-300 hover:bg-slate-800/70"
              }`}
            >
              <p className="text-xs font-bold truncate">{s.title}</p>
              <p className="text-[11px] text-slate-400 mt-0.5">
                {s.genre} • {s.target_duration_sec}s • {s.scenes_json?.length || 0} scenes • {s.source}
              </p>
            </button>
          ))}
        </div>

        <div className="lg:col-span-2 glass-panel rounded-2xl p-5">
          {!activeScript ? (
            <div className="py-16 text-center text-slate-500 text-sm">
              Generate or select a script to edit, transform, or turn into a video.
            </div>
          ) : (
            <ScriptEditorDetail
              key={`${activeScript.id}-${activeScript.updated_at}`}
              script={activeScript}
              transforming={transforming}
              onTransform={handleTransform}
              onSave={handleSaveText}
              onTurnIntoVideo={handleTurnIntoVideo}
            />
          )}
        </div>
      </div>
    </div>
  );
}

function ScriptEditorDetail({
  script,
  transforming,
  onTransform,
  onSave,
  onTurnIntoVideo,
}: {
  script: ScriptItem;
  transforming: boolean;
  onTransform: (action: "regenerate" | "expand" | "shorten" | "rewrite") => void;
  onSave: (fullText: string, title: string) => Promise<void>;
  onTurnIntoVideo: () => Promise<void>;
}) {
  const [title, setTitle] = useState(script.title);
  const [text, setText] = useState(script.full_text);
  const [saving, setSaving] = useState(false);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <input
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          className="text-lg font-bold text-white bg-transparent border-b border-slate-700 focus:border-violet-500 focus:outline-none flex-1 min-w-[200px]"
        />
        <button
          onClick={onTurnIntoVideo}
          className="px-4 py-2 rounded-xl bg-gradient-to-r from-violet-600 to-blue-600 text-white text-xs font-bold flex items-center gap-1.5"
        >
          <Video className="w-3.5 h-3.5" /> Produce Video From Script
        </button>
      </div>

      <div className="flex flex-wrap gap-2">
        {(["regenerate", "expand", "shorten", "rewrite"] as const).map((act) => (
          <button
            key={act}
            disabled={transforming}
            onClick={() => onTransform(act)}
            className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-slate-200 capitalize flex items-center gap-1.5 disabled:opacity-50"
          >
            <RefreshCw className={`w-3 h-3 ${transforming ? "animate-spin" : ""}`} />
            {act}
          </button>
        ))}
        <button
          disabled={saving}
          onClick={async () => {
            setSaving(true);
            await onSave(text, title);
            setSaving(false);
          }}
          className="px-3 py-1.5 rounded-lg bg-emerald-600/80 hover:bg-emerald-500 text-xs font-semibold text-white"
        >
          {saving ? "Saving..." : "Save Edits"}
        </button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
        <div className="p-3 rounded-xl bg-slate-900/70 border border-slate-800">
          <span className="text-violet-300 font-semibold">3-Second Hook:</span>
          <p className="text-slate-200 mt-1">{script.hook}</p>
        </div>
        <div className="p-3 rounded-xl bg-slate-900/70 border border-slate-800">
          <span className="text-blue-300 font-semibold">Plot Twist:</span>
          <p className="text-slate-200 mt-1">{script.plot_twist}</p>
        </div>
      </div>

      <textarea
        rows={11}
        value={text}
        onChange={(e) => setText(e.target.value)}
        className="w-full rounded-xl bg-slate-950/90 border border-slate-800 p-3.5 text-xs font-mono text-slate-200"
      />

      <div className="text-xs text-slate-400 space-y-1">
        <p>
          <span className="text-slate-200 font-semibold">Description:</span> {script.description}
        </p>
        <p>
          <span className="text-slate-200 font-semibold">Hashtags:</span>{" "}
          {(script.hashtags || []).join(" ")}
        </p>
      </div>
    </div>
  );
}
