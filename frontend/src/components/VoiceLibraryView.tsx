"use client";

import React, { useState } from "react";
import { Loader2, Volume2 } from "lucide-react";
import { apiFetch, mediaUrl } from "@/lib/api";
import { VoicePreset } from "@/lib/types";

export function VoiceLibraryView({ voices }: { voices: VoicePreset[] }) {
  const [genderFilter, setGenderFilter] = useState("all");
  const [sampleText, setSampleText] = useState(
    "Wait until you see what Noob just found inside the Brookhaven vault!"
  );
  const [speed, setSpeed] = useState(1.0);
  const [testingId, setTestingId] = useState<string | null>(null);
  const [audioUrls, setAudioUrls] = useState<Record<string, string>>({});
  const [error, setError] = useState("");

  const filtered = voices.filter((v) => (genderFilter === "all" ? true : v.gender === genderFilter));

  async function handleTest(v: VoicePreset) {
    setTestingId(v.id);
    setError("");
    try {
      const res = await apiFetch<{ audio_url: string; duration_sec: number }>("/api/voices/test", {
        method: "POST",
        body: JSON.stringify({
          voice_preset_id: v.id,
          text: sampleText.trim() || v.sample_text,
          speed,
        }),
      });
      setAudioUrls((prev) => ({ ...prev, [v.id]: res.audio_url }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Voice synthesis test failed");
    } finally {
      setTestingId(null);
    }
  }

  return (
    <div className="space-y-5">
      <div className="glass-panel rounded-2xl p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-2xl font-bold text-white">AI Voice Library</h2>
            <p className="text-xs text-slate-400">
              Audition male, female, narrator, horror, news anchor, and offline character voices.
            </p>
          </div>
          <div className="flex gap-1.5">
            {["all", "male", "female"].map((g) => (
              <button
                key={g}
                onClick={() => setGenderFilter(g)}
                className={`px-3 py-1.5 rounded-xl text-xs font-semibold capitalize ${
                  genderFilter === g ? "bg-violet-600 text-white" : "bg-slate-900 text-slate-400"
                }`}
              >
                {g}
              </button>
            ))}
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 items-center">
          <input
            value={sampleText}
            onChange={(e) => setSampleText(e.target.value)}
            placeholder="Custom line to audition voices..."
            className="sm:col-span-2 px-3.5 py-2.5 rounded-xl bg-slate-950 border border-slate-700 text-xs text-white"
          />
          <div className="flex items-center gap-3">
            <span className="text-xs text-slate-300 shrink-0">Speed {speed.toFixed(2)}x</span>
            <input
              type="range"
              min={0.7}
              max={1.5}
              step={0.05}
              value={speed}
              onChange={(e) => setSpeed(Number(e.target.value))}
              className="w-full accent-violet-500"
            />
          </div>
        </div>
        {error && <p className="text-xs text-rose-400">{error}</p>}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {filtered.map((v) => (
          <div key={v.id} className="glass-panel rounded-2xl p-4 space-y-3">
            <div className="flex items-start justify-between gap-2">
              <div>
                <h3 className="text-sm font-bold text-white">{v.name}</h3>
                <p className="text-[11px] text-violet-300">
                  {v.gender} • {v.style} • {v.accent} ({v.provider})
                </p>
              </div>
              <button
                disabled={testingId === v.id}
                onClick={() => handleTest(v)}
                className="px-3 py-1.5 rounded-xl bg-violet-600 hover:bg-violet-500 text-white text-xs font-semibold flex items-center gap-1.5 disabled:opacity-50"
              >
                {testingId === v.id ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <Volume2 className="w-3.5 h-3.5" />
                )}
                Audition
              </button>
            </div>
            <p className="text-xs text-slate-400">{v.description}</p>
            {audioUrls[v.id] && (
              <audio controls autoPlay className="w-full h-9" src={mediaUrl(audioUrls[v.id])} />
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
