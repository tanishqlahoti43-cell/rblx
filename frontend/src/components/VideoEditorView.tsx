"use client";

import React, { useEffect, useState } from "react";
import {
  ArrowDown,
  ArrowUp,
  Download,
  GripVertical,
  Loader2,
  Play,
  RefreshCw,
  Save,
  Wand2,
} from "lucide-react";
import { apiFetch, mediaUrl } from "@/lib/api";
import { AudioAsset, Project, Scene, VoicePreset } from "@/lib/types";

interface VideoEditorViewProps {
  projects: Project[];
  selectedProjectId: string | null;
  onSelectProject: (id: string) => void;
  audioAssets: AudioAsset[];
  voices: VoicePreset[];
  onRefreshProjects: () => Promise<void>;
}

export function VideoEditorView({
  projects,
  selectedProjectId,
  onSelectProject,
  audioAssets,
  voices,
  onRefreshProjects,
}: VideoEditorViewProps) {
  const [project, setProject] = useState<Project | null>(null);
  const [selectedSceneId, setSelectedSceneId] = useState<string | null>(null);
  const [dragIndex, setDragIndex] = useState<number | null>(null);
  const [busyMsg, setBusyMsg] = useState("");
  const [exportUrl, setExportUrl] = useState<string | null>(null);
  const [previewMode, setPreviewMode] = useState<"full" | "scene">("full");
  const [error, setError] = useState("");

  const activeId = selectedProjectId || projects[0]?.id || null;

  async function loadProject(id: string) {
    try {
      const data = await apiFetch<Project>(`/api/projects/${id}`);
      setProject(data);
      if (data.scenes && data.scenes.length > 0 && !data.scenes.find((s) => s.id === selectedSceneId)) {
        setSelectedSceneId(data.scenes[0].id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load project");
    }
  }

  useEffect(() => {
    if (!activeId) return;
    let cancelled = false;
    apiFetch<Project>(`/api/projects/${activeId}`)
      .then((data) => {
        if (cancelled) return;
        setProject(data);
        if (data.scenes && data.scenes.length > 0 && !data.scenes.find((s) => s.id === selectedSceneId)) {
          setSelectedSceneId(data.scenes[0].id);
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load project");
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeId]);

  const scenes = project?.scenes || [];
  const activeScene = scenes.find((s) => s.id === selectedSceneId) || scenes[0] || null;
  const bgmTracks = audioAssets.filter((a) => a.kind === "bgm");
  const sfxTracks = audioAssets.filter((a) => a.kind === "sfx");

  async function handleReorder(newOrderIds: string[]) {
    if (!project) return;
    setBusyMsg("Reordering timeline & rebuilding video...");
    setError("");
    try {
      const updated = await apiFetch<Project>(`/api/editor/projects/${project.id}/reorder`, {
        method: "POST",
        body: JSON.stringify({ scene_ids: newOrderIds }),
      });
      setProject(updated);
      await onRefreshProjects();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Reorder failed");
    } finally {
      setBusyMsg("");
    }
  }

  async function handleProjectSettingsSave(patch: Partial<Project>) {
    if (!project) return;
    setBusyMsg("Updating timeline settings...");
    try {
      const updated = await apiFetch<Project>(`/api/editor/projects/${project.id}`, {
        method: "PATCH",
        body: JSON.stringify(patch),
      });
      setProject(updated);
    } finally {
      setBusyMsg("");
    }
  }

  async function handleReassemble() {
    if (!project) return;
    setBusyMsg("Re-rendering edited clips and assembling MP4...");
    setError("");
    try {
      const updated = await apiFetch<Project>(`/api/editor/projects/${project.id}/assemble`, {
        method: "POST",
      });
      setProject(updated);
      await onRefreshProjects();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Assembly failed");
    } finally {
      setBusyMsg("");
    }
  }

  async function handleExport(ratio: "9:16" | "16:9" | "1:1") {
    if (!project) return;
    setBusyMsg(`Exporting ${ratio} MP4...`);
    setExportUrl(null);
    setError("");
    try {
      const res = await apiFetch<{ download_url: string }>(`/api/editor/projects/${project.id}/export`, {
        method: "POST",
        body: JSON.stringify({ aspect_ratio: ratio }),
      });
      setExportUrl(res.download_url);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Export failed");
    } finally {
      setBusyMsg("");
    }
  }

  async function handleRegenerateScene(sceneId: string, visual: boolean, audio: boolean) {
    setBusyMsg("Regenerating selected scene...");
    setError("");
    try {
      await apiFetch<Scene>(`/api/editor/scenes/${sceneId}/regenerate?visual=${visual}&audio=${audio}`, {
        method: "POST",
      });
      if (project) await loadProject(project.id);
      await onRefreshProjects();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Scene regeneration failed");
    } finally {
      setBusyMsg("");
    }
  }

  if (!project) {
    return (
      <div className="glass-panel rounded-3xl p-12 text-center text-slate-400">
        Create a video project first, then open it here to edit scenes, music, SFX, voiceovers, and export formats.
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {/* Top Editor Toolbar */}
      <div className="glass-panel rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <select
            value={project.id}
            onChange={(e) => onSelectProject(e.target.value)}
            className="px-3.5 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs font-semibold text-white"
          >
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.title} ({p.aspect_ratio})
              </option>
            ))}
          </select>

          <button
            onClick={handleReassemble}
            disabled={!!busyMsg}
            className="px-4 py-2 rounded-xl bg-violet-600 hover:bg-violet-500 text-white text-xs font-bold flex items-center gap-1.5 disabled:opacity-50"
          >
            {busyMsg ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />}
            Rebuild Full Video
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs text-slate-400">Export Format:</span>
          {(["9:16", "16:9", "1:1"] as const).map((ar) => (
            <button
              key={ar}
              disabled={!!busyMsg}
              onClick={() => handleExport(ar)}
              className="px-3 py-1.5 rounded-xl bg-slate-800 hover:bg-blue-600 text-xs font-semibold text-white transition disabled:opacity-50"
            >
              Export {ar}
            </button>
          ))}
          {exportUrl && (
            <a
              href={mediaUrl(exportUrl)}
              className="px-3.5 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold flex items-center gap-1.5"
            >
              <Download className="w-3.5 h-3.5" /> Download Export
            </a>
          )}
        </div>
      </div>

      {busyMsg && (
        <div className="px-4 py-2.5 rounded-xl bg-violet-500/15 border border-violet-500/30 text-xs text-violet-200 flex items-center gap-2">
          <Loader2 className="w-4 h-4 animate-spin" /> {busyMsg}
        </div>
      )}
      {error && (
        <div className="px-4 py-2.5 rounded-xl bg-rose-500/15 border border-rose-500/30 text-xs text-rose-300">
          {error}
        </div>
      )}

      {/* Preview + Global Mix Controls */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="lg:col-span-2 glass-panel rounded-2xl p-4 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex gap-2">
              <button
                onClick={() => setPreviewMode("full")}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold ${
                  previewMode === "full" ? "bg-violet-600 text-white" : "bg-slate-900 text-slate-400"
                }`}
              >
                Preview Entire Video
              </button>
              <button
                onClick={() => setPreviewMode("scene")}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold ${
                  previewMode === "scene" ? "bg-violet-600 text-white" : "bg-slate-900 text-slate-400"
                }`}
              >
                Preview Selected Scene
              </button>
            </div>
            <span className="text-xs text-slate-400">Duration: {project.duration_sec}s</span>
          </div>

          {previewMode === "full" ? (
            project.video_path ? (
              <video
                key={`${project.id}-${project.updated_at}`}
                controls
                className="w-full max-h-[380px] rounded-xl bg-black border border-slate-800"
                src={mediaUrl(`/api/projects/${project.id}/video`)}
              />
            ) : (
              <div className="h-64 rounded-xl bg-slate-950 flex items-center justify-center text-xs text-slate-500">
                Full video not rendered yet.
              </div>
            )
          ) : activeScene?.clip_path ? (
            <video
              key={`${activeScene.id}-${activeScene.clip_path}-${project.updated_at}`}
              controls
              className="w-full max-h-[380px] rounded-xl bg-black border border-slate-800"
              src={mediaUrl(`/api/editor/scenes/${activeScene.id}/preview`)}
            />
          ) : (
            <div className="h-64 rounded-xl bg-slate-950 flex items-center justify-center text-xs text-slate-500">
              Scene clip not rendered yet.
            </div>
          )}
        </div>

        {/* Project Audio & Caption Controls */}
        <div className="glass-panel rounded-2xl p-4 space-y-4">
          <h3 className="text-sm font-bold text-white">Audio Mix & Subtitles</h3>

          <div>
            <label className="block text-xs text-slate-300 mb-1">Background Music</label>
            <select
              value={project.bgm_asset_id || ""}
              onChange={(e) => handleProjectSettingsSave({ bgm_asset_id: e.target.value })}
              className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
            >
              <option value="">No Background Music</option>
              {bgmTracks.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name} ({b.genre})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs text-slate-300 mb-1">
              Music Volume ({Math.round((project.bgm_volume || 0) * 100)}%)
            </label>
            <input
              type="range"
              min={0}
              max={0.6}
              step={0.02}
              value={project.bgm_volume ?? 0.18}
              onChange={(e) => handleProjectSettingsSave({ bgm_volume: Number(e.target.value) })}
              className="w-full accent-violet-500"
            />
          </div>

          <div>
            <label className="block text-xs text-slate-300 mb-1">Subtitle Style</label>
            <select
              value={project.subtitle_style}
              onChange={(e) => handleProjectSettingsSave({ subtitle_style: e.target.value })}
              className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
            >
              <option value="bold_roblox">Bold Roblox Captions</option>
              <option value="classic">Classic Bottom Box</option>
              <option value="minimal">Minimal Outlined</option>
              <option value="none">Hidden</option>
            </select>
          </div>

          <p className="text-[11px] text-slate-400">
            Click &ldquo;Rebuild Full Video&rdquo; after adjusting BGM, subtitle style, or scene trims to apply changes to the final MP4.
          </p>
        </div>
      </div>

      {/* Scene Timeline (Drag & Drop) */}
      <div className="glass-panel rounded-2xl p-4">
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-sm font-bold text-white">Scene Timeline (Drag & Drop to Reorder)</h3>
          <span className="text-xs text-slate-400">{scenes.length} scenes</span>
        </div>

        <div className="flex gap-3 overflow-x-auto pb-2">
          {scenes.map((sc, idx) => (
            <div
              key={sc.id}
              draggable
              onDragStart={() => setDragIndex(idx)}
              onDragOver={(e) => e.preventDefault()}
              onDrop={() => {
                if (dragIndex === null || dragIndex === idx) return;
                const copy = [...scenes];
                const [moved] = copy.splice(dragIndex, 1);
                copy.splice(idx, 0, moved);
                setDragIndex(null);
                handleReorder(copy.map((c) => c.id));
              }}
              onClick={() => setSelectedSceneId(sc.id)}
              className={`w-52 shrink-0 rounded-xl p-3 border cursor-pointer transition ${
                activeScene?.id === sc.id
                  ? "bg-violet-600/20 border-violet-400"
                  : "bg-slate-900/80 border-slate-800 hover:border-slate-600"
              }`}
            >
              <div className="flex items-center justify-between gap-1 mb-2">
                <span className="flex items-center gap-1 text-[10px] font-bold text-violet-300">
                  <GripVertical className="w-3.5 h-3.5" /> Scene {idx + 1}
                </span>
                <div className="flex gap-1">
                  <button
                    type="button"
                    disabled={idx === 0}
                    onClick={(e) => {
                      e.stopPropagation();
                      const copy = [...scenes];
                      [copy[idx - 1], copy[idx]] = [copy[idx], copy[idx - 1]];
                      handleReorder(copy.map((c) => c.id));
                    }}
                    className="p-0.5 rounded bg-slate-800 text-slate-300 disabled:opacity-30"
                  >
                    <ArrowUp className="w-3 h-3" />
                  </button>
                  <button
                    type="button"
                    disabled={idx === scenes.length - 1}
                    onClick={(e) => {
                      e.stopPropagation();
                      const copy = [...scenes];
                      [copy[idx + 1], copy[idx]] = [copy[idx], copy[idx + 1]];
                      handleReorder(copy.map((c) => c.id));
                    }}
                    className="p-0.5 rounded bg-slate-800 text-slate-300 disabled:opacity-30"
                  >
                    <ArrowDown className="w-3 h-3" />
                  </button>
                </div>
              </div>
              <p className="text-xs font-semibold text-white truncate">{sc.title}</p>
              <p className="text-[11px] text-slate-400 truncate mt-0.5">{sc.speaker}: {sc.dialogue}</p>
              <div className="flex items-center justify-between mt-2 text-[10px] text-slate-400">
                <span>{(sc.duration_sec - sc.trim_start_sec - sc.trim_end_sec).toFixed(1)}s</span>
                <span>{sc.transition}</span>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Selected Scene Inspector */}
      {activeScene && (
        <SceneInspector
          key={`${activeScene.id}-${project.updated_at}`}
          scene={activeScene}
          sfxTracks={sfxTracks}
          voices={voices}
          busy={!!busyMsg}
          onSave={async (patch) => {
            setBusyMsg("Saving scene properties...");
            try {
              await apiFetch(`/api/editor/scenes/${activeScene.id}`, {
                method: "PATCH",
                body: JSON.stringify(patch),
              });
              await loadProject(project.id);
            } finally {
              setBusyMsg("");
            }
          }}
          onRegenerate={(v, a) => handleRegenerateScene(activeScene.id, v, a)}
          onPreviewScene={() => setPreviewMode("scene")}
        />
      )}
    </div>
  );
}

function SceneInspector({
  scene,
  sfxTracks,
  voices,
  busy,
  onSave,
  onRegenerate,
  onPreviewScene,
}: {
  scene: Scene;
  sfxTracks: AudioAsset[];
  voices: VoicePreset[];
  busy: boolean;
  onSave: (patch: Partial<Scene>) => Promise<void>;
  onRegenerate: (visual: boolean, audio: boolean) => Promise<void>;
  onPreviewScene: () => void;
}) {
  const [title, setTitle] = useState(scene.title);
  const [dialogue, setDialogue] = useState(scene.dialogue);
  const [speaker, setSpeaker] = useState(scene.speaker);
  const [environment, setEnvironment] = useState(scene.environment);
  const [cameraMotion, setCameraMotion] = useState(scene.camera_motion);
  const [transition, setTransition] = useState(scene.transition);
  const [durationSec, setDurationSec] = useState(scene.duration_sec);
  const [trimStart, setTrimStart] = useState(scene.trim_start_sec);
  const [trimEnd, setTrimEnd] = useState(scene.trim_end_sec);
  const [voiceVol, setVoiceVol] = useState(scene.voice_volume);
  const [voiceSpeed, setVoiceSpeed] = useState(scene.voice_speed);
  const [voiceId, setVoiceId] = useState(scene.voice_preset_id || "");
  const [sfxId, setSfxId] = useState(scene.sfx_asset_id || "");

  return (
    <div className="glass-panel rounded-2xl p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className="text-sm font-bold text-white">Scene Inspector: {scene.title}</h3>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={onPreviewScene}
            className="px-3 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs text-white flex items-center gap-1"
          >
            <Play className="w-3.5 h-3.5" /> Preview Scene
          </button>
          <button
            disabled={busy}
            onClick={() => onRegenerate(true, false)}
            className="px-3 py-1.5 rounded-xl bg-blue-600/80 hover:bg-blue-500 text-xs font-semibold text-white flex items-center gap-1"
          >
            <Wand2 className="w-3.5 h-3.5" /> Regenerate Visual
          </button>
          <button
            disabled={busy}
            onClick={() => onRegenerate(false, true)}
            className="px-3 py-1.5 rounded-xl bg-purple-600/80 hover:bg-purple-500 text-xs font-semibold text-white flex items-center gap-1"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Regenerate Voice
          </button>
          <button
            disabled={busy}
            onClick={() =>
              onSave({
                title,
                dialogue,
                speaker,
                environment,
                camera_motion: cameraMotion,
                transition,
                duration_sec: durationSec,
                trim_start_sec: trimStart,
                trim_end_sec: trimEnd,
                voice_volume: voiceVol,
                voice_speed: voiceSpeed,
                voice_preset_id: voiceId || null,
                sfx_asset_id: sfxId || null,
              })
            }
            className="px-4 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-xs font-bold text-white flex items-center gap-1"
          >
            <Save className="w-3.5 h-3.5" /> Save Scene
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div>
          <label className="block text-xs text-slate-400 mb-1">Title</label>
          <input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
          />
        </div>
        <div>
          <label className="block text-xs text-slate-400 mb-1">Speaker</label>
          <input
            value={speaker}
            onChange={(e) => setSpeaker(e.target.value)}
            className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
          />
        </div>
        <div>
          <label className="block text-xs text-slate-400 mb-1">Environment</label>
          <select
            value={environment}
            onChange={(e) => setEnvironment(e.target.value)}
            className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
          >
            <option value="brookhaven_street">Brookhaven Street</option>
            <option value="brookhaven_mansion">Brookhaven Mansion</option>
            <option value="horror_hallway">Horror Hallway</option>
            <option value="obby_sky">Neon Sky Obby</option>
            <option value="news_studio">BloxNews Studio</option>
            <option value="city_bank">City Bank Vault</option>
            <option value="gaming_room">Streamer Gaming Room</option>
            <option value="forest_night">Midnight Forest</option>
          </select>
        </div>
      </div>

      <div>
        <label className="block text-xs text-slate-400 mb-1">Dialogue / Narration</label>
        <textarea
          rows={2}
          value={dialogue}
          onChange={(e) => setDialogue(e.target.value)}
          className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
        />
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div>
          <label className="block text-xs text-slate-400 mb-1">Camera Motion</label>
          <select
            value={cameraMotion}
            onChange={(e) => setCameraMotion(e.target.value)}
            className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
          >
            <option value="zoom_in">Zoom In</option>
            <option value="zoom_out">Zoom Out</option>
            <option value="pan_left">Pan Left</option>
            <option value="pan_right">Pan Right</option>
            <option value="shake">Dramatic Shake</option>
          </select>
        </div>
        <div>
          <label className="block text-xs text-slate-400 mb-1">Transition</label>
          <select
            value={transition}
            onChange={(e) => setTransition(e.target.value)}
            className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
          >
            <option value="fade">Crossfade</option>
            <option value="wipeleft">Wipe Left</option>
            <option value="slideright">Slide Right</option>
            <option value="zoom">Zoom Cut</option>
            <option value="cut">Hard Cut</option>
          </select>
        </div>
        <div>
          <label className="block text-xs text-slate-400 mb-1">Sound Effect</label>
          <select
            value={sfxId}
            onChange={(e) => setSfxId(e.target.value)}
            className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
          >
            <option value="">None</option>
            {sfxTracks.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs text-slate-400 mb-1">Voice Preset</label>
          <select
            value={voiceId}
            onChange={(e) => setVoiceId(e.target.value)}
            className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
          >
            <option value="">Auto by Character</option>
            {voices.map((v) => (
              <option key={v.id} value={v.id}>
                {v.name}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
        <div>
          <label className="block text-xs text-slate-400 mb-1">Duration (s)</label>
          <input
            type="number"
            step={0.5}
            min={1.5}
            max={60}
            value={durationSec}
            onChange={(e) => setDurationSec(Number(e.target.value))}
            className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
          />
        </div>
        <div>
          <label className="block text-xs text-slate-400 mb-1">Trim Start (s)</label>
          <input
            type="number"
            step={0.2}
            min={0}
            max={10}
            value={trimStart}
            onChange={(e) => setTrimStart(Number(e.target.value))}
            className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
          />
        </div>
        <div>
          <label className="block text-xs text-slate-400 mb-1">Trim End (s)</label>
          <input
            type="number"
            step={0.2}
            min={0}
            max={10}
            value={trimEnd}
            onChange={(e) => setTrimEnd(Number(e.target.value))}
            className="w-full px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white"
          />
        </div>
        <div>
          <label className="block text-xs text-slate-400 mb-1">
            Voice Volume ({Math.round(voiceVol * 100)}%)
          </label>
          <input
            type="range"
            min={0.1}
            max={2.0}
            step={0.1}
            value={voiceVol}
            onChange={(e) => setVoiceVol(Number(e.target.value))}
            className="w-full accent-violet-500 mt-2"
          />
        </div>
        <div>
          <label className="block text-xs text-slate-400 mb-1">
            Voice Speed ({voiceSpeed.toFixed(2)}x)
          </label>
          <input
            type="range"
            min={0.7}
            max={1.5}
            step={0.05}
            value={voiceSpeed}
            onChange={(e) => setVoiceSpeed(Number(e.target.value))}
            className="w-full accent-blue-500 mt-2"
          />
        </div>
      </div>

      <div>
        <label className="block text-xs text-slate-400 mb-1">Upload Scene Image (optional)</label>
        <input
          type="file"
          accept="image/png,image/jpeg,image/webp"
          disabled={busy}
          onChange={async (e) => {
            const file = e.target.files?.[0];
            if (!file) return;
            const fd = new FormData();
            fd.append("file", file);
            await apiFetch<Scene>(`/api/editor/scenes/${scene.id}/image`, { method: "POST", body: fd });
            window.location.reload();
          }}
          className="block w-full text-xs text-slate-300 file:mr-3 file:px-3 file:py-2 file:rounded-lg file:border-0 file:bg-blue-600 file:text-white"
        />
      </div>
    </div>
  );
}
