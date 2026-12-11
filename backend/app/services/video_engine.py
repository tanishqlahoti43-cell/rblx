from __future__ import annotations

import asyncio
import shutil
import subprocess
import textwrap
from pathlib import Path
from typing import Any, Optional

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont
from sqlalchemy.orm import Session

from app.models import (
    AudioAsset,
    CharacterPreset,
    Project,
    Scene,
    Script,
    UsageLog,
    VoicePreset,
)
from app.providers.base import ProviderError
from app.providers.registry import (
    build_llm_provider,
    build_tts_provider,
    build_visual_provider,
)
from app.providers.visual_providers import ASPECT_DIMS, _load_font
from app.storage import storage
from app.ws_manager import ws_manager


def _ffmpeg_exe() -> str:
    return imageio_ffmpeg.get_ffmpeg_exe()


def _run_ffmpeg(args: list[str], timeout: int = 180) -> None:
    cmd = [_ffmpeg_exe(), "-y", *args]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0:
        err_tail = "\n".join(proc.stderr.splitlines()[-15:])
        raise RuntimeError(f"FFmpeg failed (code {proc.returncode}): {err_tail}")


def _render_subtitle_overlay(
    dialogue: str,
    speaker: str,
    width: int,
    height: int,
    subtitle_style: str,
    out_path: Path,
) -> Optional[Path]:
    if subtitle_style == "none" or not dialogue.strip():
        return None

    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    font_size = max(24, int(width * (0.044 if width <= height else 0.028)))
    font = _load_font(font_size, bold=(subtitle_style == "bold_roblox"))
    small_font = _load_font(max(16, int(font_size * 0.65)), bold=True)

    max_chars = 24 if width < height else 46
    wrapped = textwrap.wrap(dialogue.strip(), width=max_chars)[:4]
    if not wrapped:
        return None

    line_heights = []
    line_widths = []
    for line in wrapped:
        bb = draw.textbbox((0, 0), line, font=font)
        line_widths.append(bb[2] - bb[0])
        line_heights.append(bb[3] - bb[1])

    pad_x = 24
    pad_y = 14
    box_w = max(line_widths) + pad_x * 2
    box_h = sum(line_heights) + len(wrapped) * 10 + pad_y * 2
    box_x = (width - box_w) // 2
    box_y = int(height * (0.76 if subtitle_style != "classic" else 0.80))
    if box_y + box_h > height - 24:
        box_y = height - box_h - 24

    if subtitle_style in ("classic", "bold_roblox"):
        bg_alpha = 185 if subtitle_style == "classic" else 210
        border_col = (139, 92, 246, 255) if subtitle_style == "bold_roblox" else (255, 255, 255, 140)
        draw.rounded_rectangle(
            [box_x, box_y, box_x + box_w, box_y + box_h],
            radius=18,
            fill=(10, 14, 28, bg_alpha),
            outline=border_col,
            width=3 if subtitle_style == "bold_roblox" else 1,
        )

    if subtitle_style == "bold_roblox" and speaker:
        sb = draw.textbbox((0, 0), speaker.upper(), font=small_font)
        sw = sb[2] - sb[0]
        sh = sb[3] - sb[1]
        sx = (width - sw) // 2 - 12
        sy = box_y - sh - 18
        draw.rounded_rectangle([sx, sy, sx + sw + 24, sy + sh + 10], radius=10, fill=(59, 130, 246, 240))
        draw.text((sx + 12, sy + 4), speaker.upper(), fill=(255, 255, 255, 255), font=small_font)

    cur_y = box_y + pad_y
    for i, line in enumerate(wrapped):
        lw = line_widths[i]
        lx = (width - lw) // 2
        # Crisp outline for readability
        for ox, oy in ((-2, -2), (2, -2), (-2, 2), (2, 2), (0, 3)):
            draw.text((lx + ox, cur_y + oy), line, fill=(0, 0, 0, 240), font=font)
        fill_col = (250, 204, 21, 255) if (subtitle_style == "bold_roblox" and i == 0) else (255, 255, 255, 255)
        draw.text((lx, cur_y), line, fill=fill_col, font=font)
        cur_y += line_heights[i] + 10

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG")
    return out_path


def _pick_voice_for_speaker(
    db: Session,
    speaker: str,
    emotion: str,
    tts_provider_id: str,
    preset_id: Optional[str] = None,
) -> VoicePreset:
    if preset_id:
        vp = db.get(VoicePreset, preset_id)
        if vp and vp.provider == tts_provider_id:
            return vp

    presets = db.query(VoicePreset).filter(VoicePreset.provider == tts_provider_id).all()
    if not presets:
        # Return synthetic VoicePreset descriptor for external providers (openai_tts / elevenlabs)
        if tts_provider_id == "openai_tts":
            v = "onyx" if "ceo" in speaker.lower() or "horror" in emotion else ("nova" if "emma" in speaker.lower() else "alloy")
            return VoicePreset(id="dynamic-openai", name=v, provider="openai_tts", provider_voice_id=v)
        if tts_provider_id == "elevenlabs":
            return VoicePreset(id="dynamic-eleven", name="Rachel", provider="elevenlabs", provider_voice_id="21m00Tcm4TlvDq8ikWAM")
        presets = db.query(VoicePreset).all()

    low = speaker.lower()
    if "emma" in low or "girl" in low or "anchor" in low or "news" in low:
        for p in presets:
            if p.gender == "female":
                return p
    if "shadow" in low or emotion == "scary":
        for p in presets:
            if p.style == "scary":
                return p
    if "ceo" in low or "villain" in low:
        for p in presets:
            if "villain" in p.id or p.style == "dramatic":
                return p
    if "obby" in low or "commentator" in low:
        for p in presets:
            if "commentator" in p.id:
                return p
    if "noob" in low:
        for p in presets:
            if "hero" in p.id:
                return p
    return presets[0]


async def _emit_progress(
    db: Session,
    project: Project,
    stage: str,
    progress: int,
    message: str,
) -> None:
    project.current_stage = stage
    project.progress = progress
    logs = list(project.render_logs or [])
    logs.append({"stage": stage, "progress": progress, "message": message})
    project.render_logs = logs[-80:]
    db.commit()
    await ws_manager.broadcast_to_user(
        project.user_id,
        "project_progress",
        {
            "project_id": project.id,
            "status": project.status,
            "stage": stage,
            "progress": progress,
            "message": message,
        },
    )


async def _render_single_scene_clip(
    scene: Scene,
    project: Project,
    db: Session,
    work_dir: Path,
    characters: list[dict[str, Any]],
    regenerate_visual: bool = True,
    regenerate_audio: bool = True,
) -> None:
    scene.status = "generating"
    scene.error_message = None
    db.commit()

    w, h = ASPECT_DIMS.get(project.aspect_ratio, (720, 1280))
    scene_dir = work_dir / f"scene_{scene.id}"
    scene_dir.mkdir(parents=True, exist_ok=True)

    # 1. Visual Generation
    visual_path = storage.resolve(scene.visual_path)
    if regenerate_visual or not visual_path:
        visual_provider = build_visual_provider(db, project.user_id, project.visual_provider)
        vres = await visual_provider.generate_scene_visual(
            scene={
                "id": scene.id,
                "title": scene.title,
                "visual_prompt": scene.visual_prompt,
                "environment": scene.environment,
                "speaker": scene.speaker,
                "emotion": scene.emotion,
                "dialogue": scene.dialogue,
            },
            output_dir=scene_dir,
            aspect_ratio=project.aspect_ratio,
            style=project.style,
            characters=characters,
        )
        rel_vis = f"scenes/{project.id}/{scene.id}_visual{vres.file_path.suffix}"
        storage.copy_in(vres.file_path, rel_vis)
        scene.visual_path = rel_vis
        visual_path = storage.resolve(rel_vis)
        db.add(
            UsageLog(
                user_id=project.user_id,
                provider=vres.provider_used,
                operation="scene_visual",
                units=vres.units_used,
                estimated_cost_usd=vres.estimated_cost_usd,
                status="success",
                details=f"Project {project.id} Scene {scene.order_index + 1}",
            )
        )

    # 2. Voice Generation
    audio_path = storage.resolve(scene.audio_path)
    if regenerate_audio or not audio_path:
        vp = _pick_voice_for_speaker(
            db, scene.speaker, scene.emotion, project.tts_provider, scene.voice_preset_id
        )
        scene.voice_preset_id = vp.id if vp.id and not vp.id.startswith("dynamic-") else scene.voice_preset_id
        tts_provider = build_tts_provider(db, project.user_id, project.tts_provider)
        tts_out = scene_dir / "voice_raw"
        try:
            ares = await tts_provider.synthesize(
                text=scene.dialogue or scene.title,
                voice_id=vp.provider_voice_id,
                output_path=tts_out,
                speed=scene.voice_speed or vp.default_speed or 1.0,
                pitch=vp.default_pitch or "+0Hz",
                emotion=scene.emotion,
            )
        except ProviderError as exc:
            # Explicit failure reporting if paid provider failed; only fallback if using free edge_tts when offline
            if project.tts_provider == "edge_tts":
                sapi_vp = _pick_voice_for_speaker(db, scene.speaker, scene.emotion, "local_sapi")
                ares = await build_tts_provider(db, project.user_id, "local_sapi").synthesize(
                    text=scene.dialogue or scene.title,
                    voice_id=sapi_vp.provider_voice_id,
                    output_path=tts_out,
                    speed=scene.voice_speed or 1.0,
                )
            else:
                raise exc

        rel_aud = f"audio/{project.id}/{scene.id}_voice{ares.file_path.suffix}"
        storage.copy_in(ares.file_path, rel_aud)
        scene.audio_path = rel_aud
        audio_path = storage.resolve(rel_aud)
        if regenerate_audio:
            scene.duration_sec = round(max(2.8, ares.duration_sec + 0.6), 2)
        db.add(
            UsageLog(
                user_id=project.user_id,
                provider=ares.provider_used,
                operation="scene_tts",
                units=ares.units_used,
                estimated_cost_usd=ares.estimated_cost_usd,
                status="success",
                details=f"Project {project.id} Scene {scene.order_index + 1}",
            )
        )

    # 3. Render Scene MP4 Clip with motion, subtitles, audio sync & SFX
    effective_dur = max(1.5, float(scene.duration_sec) - float(scene.trim_start_sec) - float(scene.trim_end_sec))
    sub_png = _render_subtitle_overlay(
        scene.dialogue,
        scene.speaker,
        w,
        h,
        project.subtitle_style,
        scene_dir / "subtitle.png",
    )

    clip_local = scene_dir / "clip.mp4"

    def _encode_scene() -> None:
        fps = 24
        frames = max(24, int(effective_dur * fps))
        motion = scene.camera_motion or "zoom_in"
        if motion == "zoom_out":
            zp = f"zoompan=z='if(lte(zoom,1.0),1.12,max(1.0,zoom-0.0012))':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={w}x{h}:fps={fps}"
        elif motion == "pan_left":
            zp = f"zoompan=z='1.10':x='max(0,(iw-iw/zoom)*(1-on/{frames}))':y='ih/2-(ih/zoom/2)':d={frames}:s={w}x{h}:fps={fps}"
        elif motion == "pan_right":
            zp = f"zoompan=z='1.10':x='min(iw-iw/zoom,(iw-iw/zoom)*(on/{frames}))':y='ih/2-(ih/zoom/2)':d={frames}:s={w}x{h}:fps={fps}"
        elif motion == "shake":
            zp = f"zoompan=z='1.08':x='iw/2-(iw/zoom/2)+sin(on*1.4)*10':y='ih/2-(ih/zoom/2)+cos(on*1.7)*8':d={frames}:s={w}x{h}:fps={fps}"
        else:
            zp = f"zoompan=z='min(1.12,zoom+0.0012)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={w}x{h}:fps={fps}"

        fade_out_st = max(0.2, effective_dur - 0.25)
        v_chain = f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},{zp},fade=t=in:st=0:d=0.22,fade=t=out:st={fade_out_st:.2f}:d=0.22"

        inputs = ["-loop", "1", "-i", str(visual_path)]
        sfx_path = None
        if scene.sfx_asset_id:
            sfx_asset = db.get(AudioAsset, scene.sfx_asset_id)
            if sfx_asset:
                sfx_path = storage.resolve(sfx_asset.file_path)

        # Input 1: Voiceover
        inputs += ["-i", str(audio_path)]
        next_idx = 2

        if sub_png:
            inputs += ["-i", str(sub_png)]
            sub_idx = next_idx
            next_idx += 1
            v_filter = f"{v_chain}[bg];[bg][{sub_idx}:v]overlay=0:0,format=yuv420p[vout]"
        else:
            v_filter = f"{v_chain},format=yuv420p[vout]"

        vo_vol = float(scene.voice_volume if scene.voice_volume is not None else 1.0)
        if sfx_path:
            inputs += ["-i", str(sfx_path)]
            sfx_idx = next_idx
            a_filter = (
                f"[1:a]aresample=44100,aformat=channel_layouts=stereo,volume={vo_vol:.2f},apad=whole_dur={effective_dur:.2f}[vo];"
                f"[{sfx_idx}:a]aresample=44100,aformat=channel_layouts=stereo,volume=0.45,apad=whole_dur={effective_dur:.2f}[sfx];"
                f"[vo][sfx]amix=inputs=2:duration=first:normalize=0,atrim=0:{effective_dur:.2f}[aout]"
            )
        else:
            a_filter = (
                f"[1:a]aresample=44100,aformat=channel_layouts=stereo,volume={vo_vol:.2f},"
                f"apad=whole_dur={effective_dur:.2f},atrim=0:{effective_dur:.2f}[aout]"
            )

        _run_ffmpeg(
            [
                *inputs,
                "-filter_complex",
                f"{v_filter};{a_filter}",
                "-map",
                "[vout]",
                "-map",
                "[aout]",
                "-t",
                f"{effective_dur:.2f}",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "23",
                "-c:a",
                "aac",
                "-b:a",
                "160k",
                "-movflags",
                "+faststart",
                str(clip_local),
            ]
        )

    await asyncio.to_thread(_encode_scene)

    rel_clip = f"scenes/{project.id}/{scene.id}_clip.mp4"
    storage.copy_in(clip_local, rel_clip)
    scene.clip_path = rel_clip
    scene.status = "ready"
    db.commit()


def _write_srt(scenes: list[Scene], out_path: Path) -> None:
    def _fmt(sec: float) -> str:
        ms = int((sec % 1) * 1000)
        tot = int(sec)
        h = tot // 3600
        m = (tot % 3600) // 60
        s = tot % 60
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    lines = []
    cursor = 0.0
    for idx, sc in enumerate(scenes, start=1):
        dur = max(1.5, float(sc.duration_sec) - float(sc.trim_start_sec) - float(sc.trim_end_sec))
        lines.append(str(idx))
        lines.append(f"{_fmt(cursor)} --> {_fmt(cursor + dur)}")
        lines.append(f"{sc.speaker}: {sc.dialogue}")
        lines.append("")
        cursor += dur
    out_path.write_text("\n".join(lines), encoding="utf-8")


async def assemble_project_video(db: Session, project: Project, out_rel_path: Optional[str] = None) -> str:
    scenes = (
        db.query(Scene)
        .filter(Scene.project_id == project.id)
        .order_by(Scene.order_index.asc())
        .all()
    )
    if not scenes:
        raise RuntimeError("Project has no scenes to assemble.")

    clip_paths: list[Path] = []
    total_dur = 0.0
    for sc in scenes:
        cp = storage.resolve(sc.clip_path)
        if not cp:
            raise RuntimeError(f"Scene '{sc.title}' has no rendered clip.")
        clip_paths.append(cp)
        total_dur += max(1.5, float(sc.duration_sec) - float(sc.trim_start_sec) - float(sc.trim_end_sec))

    work_dir = storage.safe_path(f"scenes/{project.id}/assembly")
    work_dir.mkdir(parents=True, exist_ok=True)
    concat_txt = work_dir / "concat.txt"
    concat_txt.write_text(
        "\n".join(f"file '{str(p).replace(chr(39), chr(39)*2)}'" for p in clip_paths),
        encoding="utf-8",
    )

    merged_raw = work_dir / "merged_raw.mp4"
    final_local = work_dir / "final_output.mp4"

    bgm_path: Optional[Path] = None
    if project.bgm_asset_id:
        bgm = db.get(AudioAsset, project.bgm_asset_id)
        if bgm:
            bgm_path = storage.resolve(bgm.file_path)

    def _assemble() -> None:
        _run_ffmpeg(
            [
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_txt),
                "-c",
                "copy",
                str(merged_raw),
            ]
        )
        if bgm_path and float(project.bgm_volume or 0.0) > 0.01:
            bgm_vol = float(project.bgm_volume or 0.18)
            _run_ffmpeg(
                [
                    "-i",
                    str(merged_raw),
                    "-stream_loop",
                    "-1",
                    "-i",
                    str(bgm_path),
                    "-filter_complex",
                    (
                        f"[0:a]aresample=44100,aformat=channel_layouts=stereo[voice];"
                        f"[1:a]aresample=44100,aformat=channel_layouts=stereo,volume={bgm_vol:.2f}[bgm];"
                        f"[voice][bgm]amix=inputs=2:duration=first:normalize=0[aout]"
                    ),
                    "-map",
                    "0:v",
                    "-map",
                    "[aout]",
                    "-c:v",
                    "copy",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "192k",
                    "-shortest",
                    "-movflags",
                    "+faststart",
                    str(final_local),
                ]
            )
        else:
            shutil.copy2(merged_raw, final_local)

    await asyncio.to_thread(_assemble)

    target_rel = out_rel_path or f"videos/{project.id}.mp4"
    storage.copy_in(final_local, target_rel)

    # Save thumbnail from first scene visual
    first_vis = storage.resolve(scenes[0].visual_path)
    if first_vis and first_vis.suffix.lower() in (".png", ".jpg", ".jpeg"):
        thumb_rel = f"thumbnails/{project.id}{first_vis.suffix}"
        storage.copy_in(first_vis, thumb_rel)
        project.thumbnail_path = thumb_rel

    # Save SRT captions
    srt_local = work_dir / f"{project.id}.srt"
    _write_srt(scenes, srt_local)
    srt_rel = f"videos/{project.id}.srt"
    storage.copy_in(srt_local, srt_rel)

    project.video_path = target_rel if not out_rel_path else project.video_path
    project.duration_sec = round(total_dur, 2)
    meta = dict(project.metadata_json or {})
    meta["srt_path"] = srt_rel
    project.metadata_json = meta
    db.commit()
    return target_rel


async def run_full_video_pipeline(db: Session, project_id: str) -> None:
    project = db.get(Project, project_id)
    if not project:
        return

    project.status = "running"
    project.error_message = None
    db.commit()

    work_dir = storage.safe_path(f"scenes/{project.id}/work")
    work_dir.mkdir(parents=True, exist_ok=True)
    try:
        # Stage 1: Script Generation
        await _emit_progress(db, project, "script_generation", 12, "Understanding prompt & generating Roblox script...")
        script: Optional[Script] = db.get(Script, project.script_id) if project.script_id else None
        if not script:
            llm = build_llm_provider(db, project.user_id, project.llm_provider)
            dur_hint = (project.metadata_json or {}).get("target_duration_sec")
            res = await llm.generate_script(
                prompt=project.prompt,
                genre=project.genre,
                format_type=project.style,
                target_duration_sec=dur_hint,
            )
            script = Script(
                user_id=project.user_id,
                title=res.title,
                prompt=project.prompt,
                genre=res.genre,
                format_type=res.format_type,
                target_duration_sec=res.target_duration_sec,
                hook=res.hook,
                plot_twist=res.plot_twist,
                description=res.description,
                tags=res.tags,
                hashtags=res.hashtags,
                characters=res.characters,
                scenes_json=[
                    {
                        "title": s.title,
                        "visual_prompt": s.visual_prompt,
                        "camera_motion": s.camera_motion,
                        "environment": s.environment,
                        "speaker": s.speaker,
                        "dialogue": s.dialogue,
                        "emotion": s.emotion,
                        "sfx_hint": s.sfx_hint,
                        "transition": s.transition,
                        "duration_sec": s.duration_sec,
                    }
                    for s in res.scenes
                ],
                full_text=res.full_text,
                source="video_pipeline",
            )
            db.add(script)
            db.commit()
            db.refresh(script)
            project.script_id = script.id
            if not project.title or project.title == "Untitled Roblox Video":
                project.title = script.title
            project.genre = script.genre
            db.add(
                UsageLog(
                    user_id=project.user_id,
                    provider=res.provider_used,
                    operation="pipeline_script",
                    units=res.units_used,
                    estimated_cost_usd=res.estimated_cost_usd,
                    status="success",
                    details=f"Project {project.id}",
                )
            )
            db.commit()

        # Auto-select BGM matching genre if none chosen
        if not project.bgm_asset_id:
            bgm = db.query(AudioAsset).filter(AudioAsset.kind == "bgm", AudioAsset.genre == project.genre).first()
            if not bgm:
                bgm = db.query(AudioAsset).filter(AudioAsset.kind == "bgm").first()
            if bgm:
                project.bgm_asset_id = bgm.id
                db.commit()

        # Stage 2: Scene Planning
        await _emit_progress(db, project, "scene_planning", 25, "Planning Roblox scenes, characters, and voice assignments...")
        existing_scenes = db.query(Scene).filter(Scene.project_id == project.id).all()
        if not existing_scenes:
            for idx, sc in enumerate(script.scenes_json or []):
                sfx_id = sc.get("sfx_hint") or None
                if sfx_id and not db.get(AudioAsset, sfx_id):
                    sfx_id = None
                db.add(
                    Scene(
                        project_id=project.id,
                        order_index=idx,
                        title=str(sc.get("title") or f"Scene {idx + 1}"),
                        visual_prompt=str(sc.get("visual_prompt") or project.prompt),
                        camera_motion=str(sc.get("camera_motion") or "zoom_in"),
                        environment=str(sc.get("environment") or "brookhaven_street"),
                        speaker=str(sc.get("speaker") or "Narrator"),
                        dialogue=str(sc.get("dialogue") or ""),
                        emotion=str(sc.get("emotion") or "energetic"),
                        sfx_asset_id=sfx_id,
                        transition=str(sc.get("transition") or "fade"),
                        duration_sec=float(sc.get("duration_sec") or 5.0),
                    )
                )
            db.commit()

        scenes = db.query(Scene).filter(Scene.project_id == project.id).order_by(Scene.order_index.asc()).all()
        char_rows = db.query(CharacterPreset).all()
        characters = [{"name": c.name, "appearance_json": c.appearance_json} for c in char_rows]

        # Stage 3 & 4: Visual & Voice Generation per scene
        total = max(1, len(scenes))
        for idx, sc in enumerate(scenes):
            pct_vis = 30 + int((idx / total) * 25)
            await _emit_progress(
                db,
                project,
                "visual_generation",
                pct_vis,
                f"Generating visuals & voice for scene {idx + 1}/{total}: {sc.title}",
            )
            await _render_single_scene_clip(sc, project, db, work_dir, characters, True, True)
            pct_vo = 55 + int(((idx + 1) / total) * 20)
            await _emit_progress(
                db,
                project,
                "voice_generation",
                pct_vo,
                f"Synchronized audio & scene clip {idx + 1}/{total}",
            )

        # Stage 5: Video Assembly
        await _emit_progress(db, project, "video_assembly", 82, "Assembling scenes, transitions, subtitles, and background music...")
        await assemble_project_video(db, project)

        # Stage 6: Final Rendering
        await _emit_progress(db, project, "final_rendering", 95, "Finalizing MP4 stream and subtitles...")
        project.status = "completed"
        project.current_stage = "completed"
        project.progress = 100
        db.commit()
        await _emit_progress(db, project, "completed", 100, "Video generation complete! Ready to preview and export.")

    except Exception as exc:
        project.status = "failed"
        project.current_stage = "failed"
        project.error_message = str(exc)
        db.add(
            UsageLog(
                user_id=project.user_id,
                provider=project.visual_provider,
                operation="video_pipeline",
                units=1.0,
                estimated_cost_usd=0.0,
                status="failed",
                details=str(exc)[:300],
            )
        )
        db.commit()
        await ws_manager.broadcast_to_user(
            project.user_id,
            "project_progress",
            {
                "project_id": project.id,
                "status": "failed",
                "stage": "failed",
                "progress": project.progress,
                "message": str(exc),
            },
        )
        raise


async def regenerate_single_scene(
    db: Session,
    project: Project,
    scene: Scene,
    regenerate_visual: bool = True,
    regenerate_audio: bool = True,
) -> Scene:
    work_dir = storage.safe_path(f"scenes/{project.id}/work")
    work_dir.mkdir(parents=True, exist_ok=True)
    char_rows = db.query(CharacterPreset).all()
    characters = [{"name": c.name, "appearance_json": c.appearance_json} for c in char_rows]
    await _render_single_scene_clip(
        scene, project, db, work_dir, characters, regenerate_visual, regenerate_audio
    )
    await assemble_project_video(db, project)
    db.refresh(scene)
    return scene


async def export_project_aspect_ratio(
    db: Session,
    project: Project,
    target_aspect_ratio: str,
) -> str:
    old_ar = project.aspect_ratio
    work_dir = storage.safe_path(f"scenes/{project.id}/export_{target_aspect_ratio.replace(':', '_')}")
    work_dir.mkdir(parents=True, exist_ok=True)
    char_rows = db.query(CharacterPreset).all()
    characters = [{"name": c.name, "appearance_json": c.appearance_json} for c in char_rows]
    project.aspect_ratio = target_aspect_ratio
    db.commit()
    try:
        scenes = db.query(Scene).filter(Scene.project_id == project.id).order_by(Scene.order_index.asc()).all()
        for sc in scenes:
            # Re-render visuals at target aspect ratio while preserving voiceovers
            await _render_single_scene_clip(
                sc,
                project,
                db,
                work_dir,
                characters,
                regenerate_visual=(old_ar != target_aspect_ratio),
                regenerate_audio=False,
            )
        rel_export = f"exports/{project.id}_{target_aspect_ratio.replace(':', 'x')}.mp4"
        await assemble_project_video(db, project, out_rel_path=rel_export)
        return rel_export
    finally:
        project.aspect_ratio = old_ar
        db.commit()
