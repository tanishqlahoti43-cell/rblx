from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
import uuid

from app.database import get_db
from app.models import Project, Scene, User
from app.providers.base import ProviderError
from app.routers.projects import _serialize_project, _serialize_scene
from app.schemas import ExportRequest, ProjectEditorUpdate, SceneReorderRequest, SceneUpdateRequest
from app.security import get_current_user
from app.services.video_engine import (
    assemble_project_video,
    export_project_aspect_ratio,
    regenerate_single_scene,
)
from app.storage import storage

router = APIRouter(prefix="/api/editor", tags=["editor"])


@router.patch("/projects/{project_id}")
async def update_project_editor(
    project_id: str,
    payload: ProjectEditorUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = db.get(Project, project_id)
    if not project or project.user_id != user.id:
        raise HTTPException(status_code=404, detail="Project not found.")
    if payload.title is not None:
        project.title = payload.title
    if payload.bgm_asset_id is not None:
        project.bgm_asset_id = payload.bgm_asset_id or None
    if payload.bgm_volume is not None:
        project.bgm_volume = payload.bgm_volume
    if payload.subtitle_style is not None:
        project.subtitle_style = payload.subtitle_style
    if payload.aspect_ratio is not None:
        project.aspect_ratio = payload.aspect_ratio
    db.commit()
    db.refresh(project)
    return _serialize_project(project, include_scenes=True)


@router.patch("/scenes/{scene_id}")
def update_scene(
    scene_id: str,
    payload: SceneUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scene = db.get(Scene, scene_id)
    if not scene:
        raise HTTPException(status_code=404, detail="Scene not found.")
    project = db.get(Project, scene.project_id)
    if not project or project.user_id != user.id:
        raise HTTPException(status_code=404, detail="Project not found.")

    for field in (
        "title",
        "visual_prompt",
        "camera_motion",
        "environment",
        "speaker",
        "dialogue",
        "emotion",
        "voice_preset_id",
        "voice_speed",
        "voice_volume",
        "sfx_asset_id",
        "transition",
        "duration_sec",
        "trim_start_sec",
        "trim_end_sec",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(scene, field, val)
    db.commit()
    db.refresh(scene)
    return _serialize_scene(scene)


@router.post("/projects/{project_id}/reorder")
async def reorder_scenes(
    project_id: str,
    payload: SceneReorderRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = db.get(Project, project_id)
    if not project or project.user_id != user.id:
        raise HTTPException(status_code=404, detail="Project not found.")
    scene_map = {s.id: s for s in project.scenes}
    for idx, sid in enumerate(payload.scene_ids):
        if sid in scene_map:
            scene_map[sid].order_index = idx
    db.commit()
    if all(storage.resolve(s.clip_path) for s in project.scenes):
        await assemble_project_video(db, project)
    db.refresh(project)
    return _serialize_project(project, include_scenes=True)


@router.post("/scenes/{scene_id}/regenerate")
async def regenerate_scene(
    scene_id: str,
    visual: bool = Query(default=True),
    audio: bool = Query(default=True),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scene = db.get(Scene, scene_id)
    if not scene:
        raise HTTPException(status_code=404, detail="Scene not found.")
    project = db.get(Project, scene.project_id)
    if not project or project.user_id != user.id:
        raise HTTPException(status_code=404, detail="Project not found.")
    try:
        updated = await regenerate_single_scene(db, project, scene, regenerate_visual=visual, regenerate_audio=audio)
        return _serialize_scene(updated)
    except ProviderError as exc:
        raise HTTPException(status_code=400, detail=f"[{exc.provider}] {exc.message}")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/projects/{project_id}/assemble")
async def reassemble_project(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = db.get(Project, project_id)
    if not project or project.user_id != user.id:
        raise HTTPException(status_code=404, detail="Project not found.")
    try:
        # Re-encode any edited scene clips with updated trims/subtitles/SFX/volumes
        for sc in project.scenes:
            await regenerate_single_scene(db, project, sc, regenerate_visual=False, regenerate_audio=False)
        db.refresh(project)
        return _serialize_project(project, include_scenes=True)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/projects/{project_id}/export")
async def export_project(
    project_id: str,
    payload: ExportRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = db.get(Project, project_id)
    if not project or project.user_id != user.id:
        raise HTTPException(status_code=404, detail="Project not found.")
    try:
        rel_export = await export_project_aspect_ratio(db, project, payload.aspect_ratio)
        filename = rel_export.split("/")[-1]
        return {
            "aspect_ratio": payload.aspect_ratio,
            "export_path": rel_export,
            "download_url": f"/api/editor/exports/{filename}",
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/scenes/{scene_id}/preview")
def preview_scene_clip(
    scene_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scene = db.get(Scene, scene_id)
    if not scene:
        raise HTTPException(status_code=404, detail="Scene not found.")
    project = db.get(Project, scene.project_id)
    if not project or project.user_id != user.id:
        raise HTTPException(status_code=404, detail="Project not found.")
    path = storage.resolve(scene.clip_path)
    if not path:
        raise HTTPException(status_code=404, detail="Scene clip not rendered yet.")
    return FileResponse(path, media_type="video/mp4")


@router.get("/scenes/{scene_id}/visual")
def view_scene_visual(
    scene_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scene = db.get(Scene, scene_id)
    if not scene:
        raise HTTPException(status_code=404, detail="Scene not found.")
    project = db.get(Project, scene.project_id)
    if not project or project.user_id != user.id:
        raise HTTPException(status_code=404, detail="Project not found.")
    path = storage.resolve(scene.visual_path)
    if not path:
        raise HTTPException(status_code=404, detail="Scene visual not rendered yet.")
    return FileResponse(path, media_type="image/png")


@router.get("/exports/{filename}")
def download_export(
    filename: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Ensure filename belongs to one of the user's projects
    proj_id = filename.split("_")[0]
    project = db.get(Project, proj_id)
    if not project or project.user_id != user.id:
        raise HTTPException(status_code=403, detail="Access denied to export file.")
    path = storage.resolve(f"exports/{filename}")
    if not path:
        raise HTTPException(status_code=404, detail="Export file not found.")
    return FileResponse(
        path,
        media_type="video/mp4",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/scenes/{scene_id}/replace-image")
async def replace_scene_image(
    scene_id: str,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scene = db.get(Scene, scene_id)
    if not scene:
        raise HTTPException(status_code=404, detail="Scene not found.")
    project = db.get(Project, scene.project_id)
    if not project or project.user_id != user.id:
        raise HTTPException(status_code=404, detail="Project not found.")

    # Generate a new filename and save the uploaded file
    ext = file.filename.split(".")[-1]
    new_filename = f"scene_{scene_id}_image.{ext}"
    file_path = f"uploads/{new_filename}"
    with open(file_path, "wb") as buffer:
        content = await file.read()
        buffer.write(content)

    # Update the scene's visual_path and commit the change
    scene.visual_path = file_path
    db.commit()
    db.refresh(scene)

    return {"message": "Scene image replaced successfully.", "new_visual_path": file_path}


@router.post("/scenes/{scene_id}/image")
async def upload_scene_image(
    scene_id: str,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scene = db.get(Scene, scene_id)
    if not scene:
        raise HTTPException(status_code=404, detail="Scene not found.")
    project = db.get(Project, scene.project_id)
    if not project or project.user_id != user.id:
        raise HTTPException(status_code=404, detail="Project not found.")
    ext = (file.filename or "scene.png").rsplit(".", 1)[-1].lower()
    if ext not in ("png", "jpg", "jpeg", "webp"):
        raise HTTPException(status_code=400, detail="Only PNG, JPG, or WebP images are allowed.")
    data = await file.read()
    if len(data) > 15 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Uploaded image exceeds 15 MB limit.")
    rel = f"uploads/{project.id}_scene_{uuid.uuid4().hex[:10]}.{ext}"
    storage.save_bytes(rel, data)
    scene.visual_path = rel
    scene.status = "edited"
    db.commit()
    db.refresh(scene)
    return _serialize_scene(scene)
