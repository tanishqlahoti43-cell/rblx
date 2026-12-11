"use client";

import React, { useState } from "react";
import { HardDrive, KeyRound, Save, ShieldCheck, Trash2 } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { ApiKeyItem, StorageStats, UserSettingsData } from "@/lib/types";

interface SettingsViewProps {
  settings: UserSettingsData | null;
  apiKeys: ApiKeyItem[];
  storage: StorageStats | null;
  onRefresh: () => Promise<void>;
}

const KEY_PROVIDERS = [
  { id: "openai", label: "OpenAI API Key (GPT-4o / gpt-image-1 / TTS-1)" },
  { id: "gemini", label: "Google Gemini API Key (Gemini 2.5 / Imagen 3)" },
  { id: "elevenlabs", label: "ElevenLabs API Key (Character Voices)" },
  { id: "fal", label: "Fal.ai API Key (Cloud Diffusion Visuals)" },
  { id: "replicate", label: "Replicate API Token" },
  { id: "ollama", label: "Self-Hosted Ollama Base URL (e.g. http://127.0.0.1:11434)" },
];

export function SettingsView({ settings, apiKeys, storage, onRefresh }: SettingsViewProps) {
  const [provider, setProvider] = useState("openai");
  const [apiKeyInput, setApiKeyInput] = useState("");
  const [maxConcurrency, setMaxConcurrency] = useState(settings?.max_concurrency ?? 2);
  const [maxRetries, setMaxRetries] = useState(settings?.max_retries ?? 3);
  const [autoApprovePaid, setAutoApprovePaid] = useState(settings?.auto_approve_paid ?? false);
  const [defaultLlm, setDefaultLlm] = useState(settings?.default_llm_provider ?? "local_story_engine");
  const [defaultVis, setDefaultVis] = useState(settings?.default_visual_provider ?? "local_roblox_25d");
  const [defaultTts, setDefaultTts] = useState(settings?.default_tts_provider ?? "edge_tts");
  const [msg, setMsg] = useState("");

  async function handleSaveKey(e: React.FormEvent) {
    e.preventDefault();
    if (!apiKeyInput.trim()) return;
    await apiFetch("/api/settings/api-keys", {
      method: "POST",
      body: JSON.stringify({
        provider,
        api_key: apiKeyInput.trim(),
        extra_config: provider === "ollama" ? { base_url: apiKeyInput.trim() } : {},
        is_enabled: true,
      }),
    });
    setApiKeyInput("");
    setMsg(`Encrypted & saved credentials for ${provider}.`);
    await onRefresh();
  }

  async function handleDeleteKey(prov: string) {
    await apiFetch(`/api/settings/api-keys/${prov}`, { method: "DELETE" });
    await onRefresh();
  }

  async function handleSaveSettings() {
    await apiFetch("/api/settings", {
      method: "PATCH",
      body: JSON.stringify({
        max_concurrency: maxConcurrency,
        max_retries: maxRetries,
        auto_approve_paid: autoApprovePaid,
        default_llm_provider: defaultLlm,
        default_visual_provider: defaultVis,
        default_tts_provider: defaultTts,
      }),
    });
    setMsg("Studio settings saved.");
    await onRefresh();
  }

  async function handleCleanup() {
    const res = await apiFetch<{ removed_files: number }>("/api/settings/storage/cleanup", {
      method: "POST",
    });
    setMsg(`Cleaned ${res.removed_files} temporary export file(s).`);
    await onRefresh();
  }

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h2 className="text-2xl font-bold text-white">Studio Settings & Security</h2>
        <p className="text-xs text-slate-400">
          API keys are encrypted at rest with Fernet AES-128 + HMAC and never exposed to the frontend.
        </p>
      </div>

      {msg && (
        <div className="px-4 py-2.5 rounded-xl bg-emerald-500/15 border border-emerald-500/30 text-xs text-emerald-300">
          {msg}
        </div>
      )}

      {/* Encrypted API Keys */}
      <div className="glass-panel rounded-2xl p-5 space-y-4">
        <div className="flex items-center gap-2">
          <KeyRound className="w-4 h-4 text-violet-400" />
          <h3 className="text-sm font-bold text-white">Encrypted Provider Credentials</h3>
        </div>

        <form onSubmit={handleSaveKey} className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <select
            value={provider}
            onChange={(e) => setProvider(e.target.value)}
            className="px-3 py-2.5 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
          >
            {KEY_PROVIDERS.map((kp) => (
              <option key={kp.id} value={kp.id}>
                {kp.label}
              </option>
            ))}
          </select>
          <input
            type="password"
            value={apiKeyInput}
            onChange={(e) => setApiKeyInput(e.target.value)}
            placeholder="Paste API key or Ollama URL..."
            className="px-3.5 py-2.5 rounded-xl bg-slate-950 border border-slate-700 text-xs text-white"
          />
          <button
            type="submit"
            className="px-4 py-2.5 rounded-xl bg-violet-600 hover:bg-violet-500 text-white text-xs font-bold"
          >
            Encrypt & Save Key
          </button>
        </form>

        <div className="space-y-2">
          {apiKeys.map((k) => (
            <div
              key={k.id}
              className="flex items-center justify-between px-3.5 py-2.5 rounded-xl bg-slate-900/70 border border-slate-800 text-xs"
            >
              <div>
                <span className="font-bold text-white uppercase">{k.provider}</span>
                <span className="text-slate-400 ml-3 font-mono">{k.key_hint}</span>
              </div>
              <button
                onClick={() => handleDeleteKey(k.provider)}
                className="text-slate-400 hover:text-rose-400"
              >
                <Trash2 className="w-4 h-4" />
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* Queue, Concurrency & Default Providers */}
      <div className="glass-panel rounded-2xl p-5 space-y-4">
        <h3 className="text-sm font-bold text-white">Pipeline & Concurrency Controls</h3>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs text-slate-400 mb-1">Default Script Engine</label>
            <select
              value={defaultLlm}
              onChange={(e) => setDefaultLlm(e.target.value)}
              className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
            >
              <option value="local_story_engine">Roblox Story Engine (Local)</option>
              <option value="ollama">Ollama (Self-Hosted)</option>
              <option value="openai">OpenAI GPT-4o Mini</option>
              <option value="gemini">Google Gemini 2.5</option>
            </select>
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Default Visual Engine</label>
            <select
              value={defaultVis}
              onChange={(e) => setDefaultVis(e.target.value)}
              className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
            >
              <option value="local_roblox_25d">Roblox 2.5D Compositor (Local)</option>
              <option value="openai_image">OpenAI gpt-image-1</option>
              <option value="gemini_imagen">Google Imagen 3</option>
              <option value="fal_video">Fal.ai Visuals</option>
            </select>
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Default Voice Engine</label>
            <select
              value={defaultTts}
              onChange={(e) => setDefaultTts(e.target.value)}
              className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
            >
              <option value="edge_tts">Edge Neural TTS (Free)</option>
              <option value="local_sapi">Offline Windows SAPI TTS</option>
              <option value="openai_tts">OpenAI TTS-1</option>
              <option value="elevenlabs">ElevenLabs</option>
            </select>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs text-slate-400 mb-1">Max Worker Concurrency</label>
            <input
              type="number"
              min={1}
              max={8}
              value={maxConcurrency}
              onChange={(e) => setMaxConcurrency(Number(e.target.value))}
              className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-400 mb-1">Automatic Retries on Failure</label>
            <input
              type="number"
              min={0}
              max={10}
              value={maxRetries}
              onChange={(e) => setMaxRetries(Number(e.target.value))}
              className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
            />
          </div>
        </div>

        <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
          <input
            type="checkbox"
            checked={autoApprovePaid}
            onChange={(e) => setAutoApprovePaid(e.target.checked)}
          />
          Allow autonomous agent to invoke paid external APIs without pausing for per-run confirmation
        </label>

        <button
          onClick={handleSaveSettings}
          className="px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold flex items-center gap-1.5"
        >
          <Save className="w-3.5 h-3.5" /> Save Settings
        </button>
      </div>

      {/* Storage & Compliance */}
      {storage && (
        <div className="glass-panel rounded-2xl p-5 flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <HardDrive className="w-4 h-4 text-blue-400" />
              <h3 className="text-sm font-bold text-white">
                Object Storage ({storage.backend}) — {storage.total_mb} MB used
              </h3>
            </div>
            <p className="text-xs text-slate-400">
              Videos: {storage.by_folder_mb.videos || 0} MB • Scenes: {storage.by_folder_mb.scenes || 0} MB •
              Audio: {storage.by_folder_mb.audio || 0} MB • Exports: {storage.by_folder_mb.exports || 0} MB
            </p>
          </div>
          <button
            onClick={handleCleanup}
            className="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-white"
          >
            Clean Temp Exports
          </button>
        </div>
      )}

      <div className="glass-panel rounded-2xl p-4 flex items-start gap-3 text-xs text-slate-400">
        <ShieldCheck className="w-5 h-5 text-violet-400 shrink-0 mt-0.5" />
        <p>
          <strong className="text-slate-200">IP, Licensing & Quota Notice:</strong> Built-in audio tracks are
          synthesized royalty-free assets, and the local 2.5D renderer generates original blocky scenes without
          scraping third-party assets. Always verify Roblox IP guidelines, music licensing for custom uploads, and
          external API quotas before publishing.
        </p>
      </div>
    </div>
  );
}
