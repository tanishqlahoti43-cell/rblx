"use client";

import React, { useState } from "react";
import { Loader2, ShieldAlert, Wand2 } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { AudioAsset, NavSection, Project, ProviderInfo } from "@/lib/types";

interface CreateVideoViewProps {
  providers: ProviderInfo[];
  audioAssets: AudioAsset[];
  onCreated: (proj: Project) => void;
  onNavigate: (section: NavSection, projectId?: string) => void;
}

export function CreateVideoView({
  providers,
  audioAssets,
  onCreated,
  onNavigate,
}: CreateVideoViewProps) {
  const [prompt, setPrompt] = useState("");
  const [title, setTitle] = useState("");
  const [genre, setGenre] = useState("funny");
  const [style, setStyle] = useState("roleplay");
  const [aspectRatio, setAspectRatio] = useState<"9:16" | "16:9" | "1:1">("9:16");
  const [durationSec, setDurationSec] = useState(60);
  const [llmProvider, setLlmProvider] = useState("local_story_engine");
  const [visualProvider, setVisualProvider] = useState("local_roblox_25d");
  const [ttsProvider, setTtsProvider] = useState("edge_tts");
  const [bgmId, setBgmId] = useState("");
  const [subtitleStyle, setSubtitleStyle] = useState("bold_roblox");
  const [paidApproved, setPaidApproved] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [dialogueOverride, setDialogueOverride] = useState("");
  const [referenceImage, setReferenceImage] = useState<File | null>(null);

  const llmList = providers.filter((p) => p.category === "llm");
  const visList = providers.filter((p) => p.category === "visual");
  const ttsList = providers.filter((p) => p.category === "tts");
  const bgmList = audioAssets.filter((a) => a.kind === "bgm");

  const selectedPaid = [llmProvider, visualProvider, ttsProvider].filter((id) =>
    providers.find((p) => p.id === id && p.is_paid)
  );

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!prompt.trim()) return;
    setError("");
    setLoading(true);
    try {
      const proj = await apiFetch<Project>("/api/projects", {
        method: "POST",
        body: JSON.stringify({
          prompt: prompt.trim(),
          title: title.trim() || undefined,
          genre,
          style,
          aspect_ratio: aspectRatio,
          target_duration_sec: durationSec,
          llm_provider: llmProvider,
          visual_provider: visualProvider,
          tts_provider: ttsProvider,
          bgm_asset_id: bgmId || undefined,
          subtitle_style: subtitleStyle,
          paid_approved: paidApproved,
          dialogue_override: dialogueOverride.trim() || undefined,
        }),
      });
      onCreated(proj);
      onNavigate("home", proj.id);

      if (referenceImage) {
        const fd = new FormData();
        fd.append("file", referenceImage);
        await apiFetch(`/api/projects/${proj.id}/images`, { method: "POST", body: fd });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to queue video project");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="glass-panel rounded-3xl p-6 sm:p-8 max-w-4xl">
      <h2 className="text-2xl font-bold text-white mb-1">Create Video Studio</h2>
      <p className="text-sm text-slate-400 mb-6">
        Configure storytelling style, aspect ratio, AI providers, music, and captions.
      </p>

      <form onSubmit={handleSubmit} className="space-y-5">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1.5">
              Project Title (optional)
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Auto-generated if left blank"
              className="w-full px-3.5 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700 text-sm text-white"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1.5">
              Target Duration (seconds)
            </label>
            <input
              type="number"
              min={15}
              max={900}
              value={durationSec}
              onChange={(e) => setDurationSec(Number(e.target.value))}
              className="w-full px-3.5 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700 text-sm text-white"
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-300 mb-1.5">
            Video Prompt / Concept
          </label>
          <textarea
            rows={4}
            required
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="e.g. Create a Roblox horror story with unexpected twists about an abandoned Brookhaven school at 3 AM..."
            className="w-full px-4 py-3 rounded-2xl bg-slate-900/90 border border-slate-700 text-sm text-white"
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1.5">Genre</label>
            <select
              value={genre}
              onChange={(e) => setGenre(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700 text-sm text-white"
            >
              <option value="funny">Funny</option>
              <option value="horror">Horror</option>
              <option value="dramatic">Dramatic / Millionaire</option>
              <option value="news">Roblox News</option>
              <option value="gameplay">Gameplay Commentary</option>
              <option value="mystery">Mystery</option>
              <option value="action">Action</option>
              <option value="emotional">Emotional</option>
              <option value="educational">Educational</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1.5">Format Style</label>
            <select
              value={style}
              onChange={(e) => setStyle(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700 text-sm text-white"
            >
              <option value="roleplay">Roblox Roleplay Story</option>
              <option value="cinematic">Roblox Cinematic</option>
              <option value="horror">Roblox Horror</option>
              <option value="gameplay">Gameplay Commentary</option>
              <option value="news">BloxNews Broadcast</option>
              <option value="storytelling">Storytelling</option>
              <option value="educational">Educational</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1.5">Aspect Ratio</label>
            <select
              value={aspectRatio}
              onChange={(e) => setAspectRatio(e.target.value as "9:16" | "16:9" | "1:1")}
              className="w-full px-3.5 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700 text-sm text-white"
            >
              <option value="9:16">9:16 (YouTube Shorts / TikTok)</option>
              <option value="16:9">16:9 (YouTube Long-Form)</option>
              <option value="1:1">1:1 (Square Feed)</option>
            </select>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1.5">Script LLM Provider</label>
            <select
              value={llmProvider}
              onChange={(e) => setLlmProvider(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700 text-sm text-white"
            >
              {llmList.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} {p.is_paid ? "(Paid)" : "(Free)"}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1.5">Visual Engine</label>
            <select
              value={visualProvider}
              onChange={(e) => setVisualProvider(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700 text-sm text-white"
            >
              {visList.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} {p.is_paid ? "(Paid)" : "(Local)"}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1.5">Voice TTS Engine</label>
            <select
              value={ttsProvider}
              onChange={(e) => setTtsProvider(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700 text-sm text-white"
            >
              {ttsList.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} {p.is_paid ? "(Paid)" : "(Free)"}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1.5">
              Background Music Track
            </label>
            <select
              value={bgmId}
              onChange={(e) => setBgmId(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700 text-sm text-white"
            >
              <option value="">Auto-match to genre</option>
              {bgmList.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name} ({b.genre})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-300 mb-1.5">Subtitle Style</label>
            <select
              value={subtitleStyle}
              onChange={(e) => setSubtitleStyle(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700 text-sm text-white"
            >
              <option value="bold_roblox">Bold Roblox Captions (Speaker + Highlight)</option>
              <option value="classic">Classic Bottom Box</option>
              <option value="minimal">Minimal Outlined Text</option>
              <option value="none">No Burned-In Subtitles</option>
            </select>
          </div>
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-300 mb-1.5">
            Dialogue / Narration (optional)
          </label>
          <textarea
            rows={3}
            value={dialogueOverride}
            onChange={(e) => setDialogueOverride(e.target.value)}
            placeholder="Add exact lines, character dialogue, or narration you want included..."
            className="w-full px-4 py-3 rounded-2xl bg-slate-900/90 border border-slate-700 text-sm text-white"
          />
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-300 mb-1.5">
            Reference Image (optional)
          </label>
          <input
            type="file"
            accept="image/png,image/jpeg,image/webp"
            onChange={(e) => setReferenceImage(e.target.files?.[0] || null)}
            className="block w-full text-xs text-slate-300 file:mr-3 file:px-3 file:py-2 file:rounded-lg file:border-0 file:bg-violet-600 file:text-white"
          />
        </div>

        {selectedPaid.length > 0 && (
          <div className="rounded-2xl p-4 bg-amber-500/10 border border-amber-500/30 flex items-start gap-3">
            <ShieldAlert className="w-5 h-5 text-amber-400 shrink-0 mt-0.5" />
            <div className="text-xs text-amber-200 space-y-2">
              <p className="font-semibold">
                Paid external provider(s) selected: {selectedPaid.join(", ")}
              </p>
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={paidApproved}
                  onChange={(e) => setPaidApproved(e.target.checked)}
                />
                I authorize using my configured paid API credits for this production.
              </label>
            </div>
          </div>
        )}

        {error && (
          <p className="text-xs text-rose-400 bg-rose-500/10 border border-rose-500/30 rounded-xl px-3 py-2">
            {error}
          </p>
        )}

        <button
          type="submit"
          disabled={loading}
          className="px-6 py-3 rounded-2xl bg-gradient-to-r from-violet-600 to-blue-600 hover:from-violet-500 hover:to-blue-500 text-white font-bold text-sm flex items-center gap-2 disabled:opacity-50"
        >
          {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Wand2 className="w-4 h-4" />}
          Start Video Production
        </button>
      </form>
    </div>
  );
}
