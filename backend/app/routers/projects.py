from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Job, Project, Scene, Script, User, UserSettings
from app.providers.llm_providers import detect_prompt_intent
from app.providers.registry import is_paid_provider
from app.schemas import ProjectCreateRequest
from app.security import get_current_user
from app.storage import storage

router = APIRouter(prefix="/api/projects", tags=["projects"])


def _serialize_scene(sc: Scene) -> dict:
    return {
        "id": sc.id,
        "project_id": sc.project_id,
        "order_index": sc.order_index,
        "title": sc.title,
        "visual_prompt": sc.visual_prompt,
        "camera_motion": sc.camera_motion,
        "environment": sc.environment,
        "speaker": sc.speaker,
        "dialogue": sc.dialogue,
        "emotion": sc.emotion,
        "voice_preset_id": sc.voice_preset_id,
        "voice_speed": sc.voice_speed,
        "voice_volume": sc.voice_volume,
        "sfx_asset_id": sc.sfx_asset_id,
        "transition": sc.transition,
        "duration_sec": sc.duration_sec,
        "trim_start_sec": sc.trim_start_sec,
        "trim_end_sec": sc.trim_end_sec,
        "visual_path": sc.visual_path,
        "audio_path": sc.audio_path,
        "clip_path": sc.clip_path,
        "status": sc.status,
        "error_message": sc.error_message,
    }


def _serialize_project(p: Project, include_scenes: bool = False) -> dict:
    data = {
        "id": p.id,
        "script_id": p.script_id,
        "title": p.title,
        "prompt": p.prompt,
        "genre": p.genre,
        "style": p.style,
        "aspect_ratio": p.aspect_ratio,
        "status": p.status,
        "current_stage": p.current_stage,
        "progress": p.progress,
        "llm_provider": p.llm_provider,
        "visual_provider": p.visual_provider,
        "tts_provider": p.tts_provider,
        "bgm_asset_id": p.bgm_asset_id,
        "bgm_volume": p.bgm_volume,
        "subtitle_style": p.subtitle_style,
        "video_path": p.video_path,
        "thumbnail_path": p.thumbnail_path,
        "duration_sec": p.duration_sec,
        "error_message": p.error_message,
        "render_logs": p.render_logs or [],
        "metadata_json": p.metadata_json or {},
        "created_at": p.created_at.isoformat() if p.created_at else None,
        "updated_at": p.updated_at.isoformat() if p.updated_at else None,
        "scene_count": len(p.scenes) if p.scenes is not None else 0,
    }
    if include_scenes:
        data["scenes"] = [_serialize_scene(s) for s in p.scenes]
    return data


@router.get("")
def list_projects(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Project)
        .filter(Project.user_id == user.id)
        .order_by(Project.created_at.desc())
        .all()
    )
    return [_serialize_project(p, include_scenes=False) for p in rows]


@router.post("")
def create_project(
    payload: ProjectCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    us = db.query(UserSettings).filter(UserSettings.user_id == user.id).first()
    llm_p = payload.llm_provider or (us.default_llm_provider if us else "local_story_engine")
    vis_p = payload.visual_provider or (us.default_visual_provider if us else "local_roblox_25d")
    tts_p = payload.tts_provider or (us.default_tts_provider if us else "edge_tts")
    max_retries = us.max_retries if us else 3
    auto_paid = bool(us.auto_approve_paid) if us else False

    if payload.script_id:
        script = db.get(Script, payload.script_id)
        if not script or script.user_id != user.id:
            raise HTTPException(status_code=404, detail="Referenced script not found.")

    effective_prompt = payload.prompt.strip()
    if payload.dialogue_override and payload.dialogue_override.strip():
        effective_prompt += "\n\nDialogue / narration guidance:\n" + payload.dialogue_override.strip()

    detected_g, detected_fmt, detected_dur = detect_prompt_intent(
        effective_prompt, payload.genre, payload.style, payload.target_duration_sec
    )

    paid_list = [p for p in (llm_p, vis_p, tts_p) if is_paid_provider(p)]
    needs_approval = bool(paid_list) and not (payload.paid_approved or auto_paid)

    project = Project(
        user_id=user.id,
        script_id=payload.script_id,
        title=payload.title or "Untitled Roblox Video",
        prompt=effective_prompt,
        genre=payload.genre or detected_g,
        style=payload.style or detected_fmt,
        aspect_ratio=payload.aspect_ratio,
        status="awaiting_approval" if needs_approval else "queued",
        current_stage="awaiting_approval" if needs_approval else "queued",
        progress=0,
        llm_provider=llm_p,
        visual_provider=vis_p,
        tts_provider=tts_p,
        bgm_asset_id=payload.bgm_asset_id,
        subtitle_style=payload.subtitle_style,
        metadata_json={
            "target_duration_sec": detected_dur,
            "paid_services": paid_list,
            "dialogue_override": (payload.dialogue_override or "").strip(),
            "reference_images": [],
        },
    )
    db.add(project)
    db.commit()
    db.refresh(project)

    job = Job(
        user_id=user.id,
        project_id=project.id,
        job_type="video_generation",
        status="awaiting_approval" if needs_approval else "queued",
        max_attempts=max(1, max_retries),
        approval_reason=(
            f"Paid external provider(s) selected: {', '.join(paid_list)}"
            if needs_approval
            else None
        ),
        payload_json={"project_id": project.id},
    )
    db.add(job)
    db.commit()
    return _serialize_project(project, include_scenes=True)


@router.post("/{project_id}/approve")
def approve_paid_project(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = db.get(Project, project_id)
    if not project or project.user_id != user.id:
        raise HTTPException(status_code=404, detail="Project not found.")
    project.status = "queued"
    project.current_stage = "queued"
    jobs = db.query(Job).filter(Job.project_id == project.id, Job.status == "awaiting_approval").all()
    for j in jobs:
        j.status = "queued"
    db.commit()
    db.refresh(project)
    return _serialize_project(project, include_scenes=True)


@router.post("/{project_id}/retry")
def retry_project(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = db.get(Project, project_id)
    if not project or project.user_id != user.id:
        raise HTTPException(status_code=404, detail="Project not found.")
    project.status = "queued"
    project.current_stage = "queued"
    project.error_message = None
    us = db.query(UserSettings).filter(UserSettings.user_id == user.id).first()
    db.add(
        Job(
            user_id=user.id,
            project_id=project.id,
            job_type="video_generation",
            status="queued",
            max_attempts=us.max_retries if us else 3,
            payload_json={"project_id": project.id, "retry": True},
        )
    )
    db.commit()
    db.refresh(project)
    return _serialize_project(project, include_scenes=True)


@router.get("/{project_id}")
def get_project(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = db.get(Project, project_id)
    if not project or project.user_id != user.id:
        raise HTTPException(status_code=404, detail="Project not found.")
    return _serialize_project(project, include_scenes=True)


@router.delete("/{project_id}")
def delete_project(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = db.get(Project, project_id)
    if not project or project.user_id != user.id:
        raise HTTPException(status_code=404, detail="Project not found.")
    storage.delete(project.video_path)
    storage.delete(project.thumbnail_path)
    for sc in project.scenes:
        storage.delete(sc.visual_path)
        storage.delete(sc.audio_path)
        storage.delete(sc.clip_path)
    db.delete(project)
    db.commit()
    return {"deleted": True, "id": project_id}


@router.get("/{project_id}/video")
def stream_project_video(
    project_id: str,
    download: bool = False,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = db.get(Project, project_id)
    if not project or project.user_id != user.id:
        raise HTTPException(status_code=404, detail="Project not found.")
    path = storage.resolve(project.video_path)
    if not path:
        raise HTTPException(status_code=404, detail="Rendered video file is not available yet.")
    filename = f"{project.title[:40].strip().replace(' ', '_') or 'roblox_video'}.mp4"
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'} if download else {}
    return FileResponse(path, media_type="video/mp4", headers=headers)


@router.get("/{project_id}/srt")
def download_project_srt(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = db.get(Project, project_id)
    if not project or project.user_id != user.id:
        raise HTTPException(status_code=404, detail="Project not found.")
    srt_rel = (project.metadata_json or {}).get("srt_path")
    path = storage.resolve(srt_rel)
    if not path:
        raise HTTPException(status_code=404, detail="Subtitle file not found.")
    return FileResponse(
        path,
        media_type="text/plain",
        headers={"Content-Disposition": f'attachment; filename="{project.id}.srt"'},
    )


@router.get("/{project_id}/thumbnail")
def get_project_thumbnail(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = db.get(Project, project_id)
    if not project or project.user_id != user.id:
        raise HTTPException(status_code=404, detail="Project not found.")
    path = storage.resolve(project.thumbnail_path)
    if not path:
        raise HTTPException(status_code=404, detail="Thumbnail not found.")
    return FileResponse(path, media_type="image/png")


@router.post("/{project_id}/reference-images")
def upload_reference_images(
    project_id: str,
    files: list[UploadFile] = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = db.get(Project, project_id)
    if not project or project.user_id != user.id:
        raise HTTPException(status_code=404, detail="Project not found.")

    file_urls = []
    for file in files:
        if file.content_type not in ["image/png", "image/jpeg", "image/jpg"]:
            raise HTTPException(status_code=400, detail="Invalid file type. Only PNG and JPEG images are allowed.")
        if file.size > 5 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="File size exceeds the 5MB limit.")

        # Save the file to storage
        file_path = f"projects/{project_id}/references/{uuid.uuid4()}.{file.filename.split('.')[-1]}"
        storage.save(file.file, file_path)
        file_urls.append(storage.resolve(file_path))

    # Update the project's metadata with the new reference image URLs
    metadata = project.metadata_json or {}
    metadata["reference_images"] = metadata.get("reference_images", []) + file_urls
    project.metadata_json = metadata
    db.commit()
    db.refresh(project)

    return {"uploaded": True, "file_urls": file_urls}


@router.post("/{project_id}/images")
async def upload_project_image(
    project_id: str,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = db.get(Project, project_id)
    if not project or project.user_id != user.id:
        raise HTTPException(status_code=404, detail="Project not found.")
    ext = (file.filename or "reference.png").rsplit(".", 1)[-1].lower()
    if ext not in ("png", "jpg", "jpeg", "webp"):
        raise HTTPException(status_code=400, detail="Only PNG, JPG, or WebP images are allowed.")
    data = await file.read()
    if len(data) > 15 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Uploaded image exceeds 15 MB limit.")
    rel = f"uploads/{project.id}_reference_{uuid.uuid4().hex[:10]}.{ext}"
    storage.save_bytes(rel, data)
    meta = dict(project.metadata_json or {})
    images = list(meta.get("reference_images") or [])
    images.append(rel)
    meta["reference_images"] = images[-10:]
    project.metadata_json = meta
    db.commit()
    db.refresh(project)
    return {"uploaded": rel, "reference_images": meta["reference_images"]}
