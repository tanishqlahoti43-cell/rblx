"use client";

import React, { useState } from "react";
import { Plus, Search, Trash2, Upload, Video } from "lucide-react";
import { apiFetch, mediaUrl } from "@/lib/api";
import {
  AudioAsset,
  CharacterPreset,
  NavSection,
  Project,
  ScriptItem,
  TemplateItem,
} from "@/lib/types";

interface ScriptLibraryViewProps {
  scripts: ScriptItem[];
  characters: CharacterPreset[];
  audioAssets: AudioAsset[];
  templates: TemplateItem[];
  onRefreshLibrary: () => Promise<void>;
  onRefreshScripts: () => Promise<void>;
  onProjectCreated: (proj: Project) => void;
  onNavigate: (section: NavSection, projectId?: string) => void;
}

export function ScriptLibraryView({
  scripts,
  characters,
  audioAssets,
  templates,
  onRefreshLibrary,
  onRefreshScripts,
  onProjectCreated,
  onNavigate,
}: ScriptLibraryViewProps) {
  const [tab, setTab] = useState<"scripts" | "characters" | "audio" | "templates">("scripts");
  const [query, setQuery] = useState("");
  const [charName, setCharName] = useState("");
  const [charRole, setCharRole] = useState("Protagonist");
  const [charShirt, setCharShirt] = useState("#8B5CF6");
  const [uploadName, setUploadName] = useState("");
  const [uploadKind, setUploadKind] = useState<"bgm" | "sfx">("bgm");
  const [uploadFile, setUploadFile] = useState<File | null>(null);

  const filteredScripts = scripts.filter(
    (s) =>
      s.title.toLowerCase().includes(query.toLowerCase()) ||
      s.genre.toLowerCase().includes(query.toLowerCase()) ||
      s.prompt.toLowerCase().includes(query.toLowerCase())
  );

  async function handleProduce(script: ScriptItem) {
    const proj = await apiFetch<Project>("/api/projects", {
      method: "POST",
      body: JSON.stringify({
        prompt: script.prompt,
        title: script.title,
        script_id: script.id,
        genre: script.genre,
        style: script.format_type,
        aspect_ratio: script.format_type === "cinematic" ? "16:9" : "9:16",
      }),
    });
    onProjectCreated(proj);
    onNavigate("home", proj.id);
  }

  async function handleDeleteScript(id: string) {
    await apiFetch(`/api/scripts/${id}`, { method: "DELETE" });
    await onRefreshScripts();
  }

  async function handleAddCharacter(e: React.FormEvent) {
    e.preventDefault();
    if (!charName.trim()) return;
    await apiFetch("/api/library/characters", {
      method: "POST",
      body: JSON.stringify({
        name: charName.trim(),
        role: charRole.trim(),
        appearance_json: { skin: "#F7D348", shirt: charShirt, pants: "#1E293B", accessory: "headphones" },
      }),
    });
    setCharName("");
    await onRefreshLibrary();
  }

  async function handleUploadAudio(e: React.FormEvent) {
    e.preventDefault();
    if (!uploadFile || !uploadName.trim()) return;
    const fd = new FormData();
    fd.append("name", uploadName.trim());
    fd.append("kind", uploadKind);
    fd.append("genre", "custom");
    fd.append("file", uploadFile);
    await apiFetch("/api/library/audio/upload", { method: "POST", body: fd });
    setUploadName("");
    setUploadFile(null);
    await onRefreshLibrary();
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-white">Roblox Content Library</h2>
          <p className="text-xs text-slate-400">
            Reusable scripts, video ideas, character presets, BGM/SFX tracks, and production templates.
          </p>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {(
            [
              ["scripts", `Scripts (${scripts.length})`],
              ["characters", `Characters (${characters.length})`],
              ["audio", `Music & SFX (${audioAssets.length})`],
              ["templates", `Templates (${templates.length})`],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              onClick={() => setTab(id)}
              className={`px-3.5 py-2 rounded-xl text-xs font-semibold ${
                tab === id ? "bg-violet-600 text-white" : "bg-slate-900 text-slate-400"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {tab === "scripts" && (
        <div className="space-y-4">
          <div className="relative max-w-md">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search scripts by title, genre, or topic..."
              className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
            />
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {filteredScripts.map((s) => (
              <div key={s.id} className="glass-panel rounded-2xl p-4 flex flex-col justify-between gap-3">
                <div>
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <span className="text-[10px] px-2 py-0.5 rounded-full bg-violet-500/20 text-violet-300 uppercase">
                      {s.genre}
                    </span>
                    <span className="text-[10px] text-slate-400">{s.source}</span>
                  </div>
                  <h3 className="text-sm font-bold text-white line-clamp-1">{s.title}</h3>
                  <p className="text-xs text-slate-400 line-clamp-2 mt-1">{s.hook}</p>
                </div>
                <div className="flex items-center justify-between pt-2 border-t border-slate-800">
                  <button
                    onClick={() => handleProduce(s)}
                    className="px-3 py-1.5 rounded-lg bg-violet-600 hover:bg-violet-500 text-xs font-semibold text-white flex items-center gap-1"
                  >
                    <Video className="w-3.5 h-3.5" /> Produce Video
                  </button>
                  <button
                    onClick={() => handleDeleteScript(s.id)}
                    className="p-1.5 rounded-lg text-slate-400 hover:text-rose-400"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "characters" && (
        <div className="space-y-4">
          <form onSubmit={handleAddCharacter} className="glass-panel rounded-2xl p-4 flex flex-wrap items-end gap-3">
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Character Name</label>
              <input
                value={charName}
                onChange={(e) => setCharName(e.target.value)}
                placeholder="e.g. Detective Blox"
                className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
              />
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Role</label>
              <input
                value={charRole}
                onChange={(e) => setCharRole(e.target.value)}
                className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
              />
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Shirt Color</label>
              <input
                type="color"
                value={charShirt}
                onChange={(e) => setCharShirt(e.target.value)}
                className="h-9 w-14 rounded-lg bg-slate-900 border border-slate-700"
              />
            </div>
            <button
              type="submit"
              className="px-4 py-2 rounded-xl bg-violet-600 text-white text-xs font-semibold flex items-center gap-1"
            >
              <Plus className="w-3.5 h-3.5" /> Save Character
            </button>
          </form>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {characters.map((c) => (
              <div key={c.id} className="glass-panel rounded-2xl p-4 space-y-2">
                <div className="flex items-center gap-3">
                  <div
                    className="w-10 h-10 rounded-xl border border-white/20"
                    style={{ backgroundColor: c.appearance_json?.shirt || "#3B82F6" }}
                  />
                  <div>
                    <h4 className="text-sm font-bold text-white">{c.name}</h4>
                    <p className="text-xs text-violet-300">{c.role}</p>
                  </div>
                </div>
                <p className="text-xs text-slate-400">{c.backstory || "Custom reusable Roblox avatar preset."}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "audio" && (
        <div className="space-y-4">
          <form onSubmit={handleUploadAudio} className="glass-panel rounded-2xl p-4 flex flex-wrap items-end gap-3">
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Track Name</label>
              <input
                value={uploadName}
                onChange={(e) => setUploadName(e.target.value)}
                placeholder="My Custom Track"
                className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
              />
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">Type</label>
              <select
                value={uploadKind}
                onChange={(e) => setUploadKind(e.target.value as "bgm" | "sfx")}
                className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
              >
                <option value="bgm">Background Music</option>
                <option value="sfx">Sound Effect</option>
              </select>
            </div>
            <input
              type="file"
              accept=".wav,.mp3,.ogg,.m4a"
              onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
              className="text-xs text-slate-300"
            />
            <button
              type="submit"
              className="px-4 py-2 rounded-xl bg-blue-600 text-white text-xs font-semibold flex items-center gap-1"
            >
              <Upload className="w-3.5 h-3.5" /> Upload Audio
            </button>
          </form>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {audioAssets.map((a) => (
              <div key={a.id} className="glass-panel rounded-2xl p-4 flex items-center justify-between gap-3">
                <div className="min-w-0">
                  <p className="text-xs font-bold text-white">{a.name}</p>
                  <p className="text-[11px] text-slate-400">
                    {a.kind.toUpperCase()} • {a.genre} • {a.duration_sec}s
                  </p>
                  <p className="text-[10px] text-slate-500">{a.license_info}</p>
                </div>
                <audio controls className="h-8 w-44" src={mediaUrl(`/api/library/audio/${a.id}/stream`)} />
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "templates" && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {templates.map((t) => (
            <div key={t.id} className="glass-panel rounded-2xl p-4 space-y-2">
              <div className="flex items-center justify-between">
                <h4 className="text-sm font-bold text-white">{t.name}</h4>
                <span className="text-[10px] px-2 py-0.5 rounded-full bg-blue-500/20 text-blue-300">
                  {t.default_aspect_ratio}
                </span>
              </div>
              <p className="text-xs text-slate-400">{t.description}</p>
              <p className="text-[11px] text-slate-300 bg-slate-950/70 p-2.5 rounded-xl border border-slate-800">
                {t.prompt_template}
              </p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
