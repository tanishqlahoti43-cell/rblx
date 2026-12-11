from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Script, User, UserSettings
from app.providers.base import ProviderError
from app.schemas import ScriptGenerateRequest, ScriptTransformRequest, ScriptUpdate
from app.security import get_current_user
from app.services.script_engine import generate_scripts_service, transform_script_service

router = APIRouter(prefix="/api/scripts", tags=["scripts"])


def _serialize_script(s: Script) -> dict:
    return {
        "id": s.id,
        "title": s.title,
        "prompt": s.prompt,
        "genre": s.genre,
        "format_type": s.format_type,
        "target_duration_sec": s.target_duration_sec,
        "hook": s.hook,
        "plot_twist": s.plot_twist,
        "description": s.description,
        "tags": s.tags or [],
        "hashtags": s.hashtags or [],
        "characters": s.characters or [],
        "scenes_json": s.scenes_json or [],
        "full_text": s.full_text,
        "source": s.source,
        "created_at": s.created_at.isoformat() if s.created_at else None,
        "updated_at": s.updated_at.isoformat() if s.updated_at else None,
    }


@router.get("")
def list_scripts(
    genre: Optional[str] = None,
    source: Optional[str] = None,
    q: Optional[str] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Script).filter(Script.user_id == user.id)
    if genre:
        query = query.filter(Script.genre == genre)
    if source:
        query = query.filter(Script.source == source)
    rows = query.order_by(Script.created_at.desc()).limit(250).all()
    if q:
        ql = q.lower()
        rows = [r for r in rows if ql in r.title.lower() or ql in r.prompt.lower() or ql in r.full_text.lower()]
    return [_serialize_script(r) for r in rows]


@router.post("/generate")
async def generate_scripts(
    payload: ScriptGenerateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    us = db.query(UserSettings).filter(UserSettings.user_id == user.id).first()
    llm_p = payload.llm_provider or (us.default_llm_provider if us else "local_story_engine")
    try:
        scripts = await generate_scripts_service(
            db=db,
            user_id=user.id,
            prompt=payload.prompt,
            llm_provider_id=llm_p,
            genre=payload.genre,
            format_type=payload.format_type,
            target_duration_sec=payload.target_duration_sec,
            batch_count=payload.batch_count,
            save_to_library=payload.save_to_library,
            source="batch" if payload.batch_count > 1 else "manual",
        )
        return {"count": len(scripts), "scripts": [_serialize_script(s) for s in scripts]}
    except ProviderError as exc:
        raise HTTPException(status_code=400, detail=f"[{exc.provider}] {exc.message}")


@router.post("/{script_id}/transform")
async def transform_script(
    script_id: str,
    payload: ScriptTransformRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    script = db.get(Script, script_id)
    if not script or script.user_id != user.id:
        raise HTTPException(status_code=404, detail="Script not found.")
    us = db.query(UserSettings).filter(UserSettings.user_id == user.id).first()
    llm_p = payload.llm_provider or (us.default_llm_provider if us else "local_story_engine")
    try:
        updated = await transform_script_service(
            db=db,
            user_id=user.id,
            script=script,
            action=payload.action,
            llm_provider_id=llm_p,
            style_override=payload.style_override,
        )
        return _serialize_script(updated)
    except ProviderError as exc:
        raise HTTPException(status_code=400, detail=f"[{exc.provider}] {exc.message}")


@router.patch("/{script_id}")
def update_script(
    script_id: str,
    payload: ScriptUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    script = db.get(Script, script_id)
    if not script or script.user_id != user.id:
        raise HTTPException(status_code=404, detail="Script not found.")
    for field in ("title", "genre", "hook", "plot_twist", "description", "tags", "hashtags", "scenes_json", "full_text"):
        val = getattr(payload, field)
        if val is not None:
            setattr(script, field, val)
    db.commit()
    db.refresh(script)
    return _serialize_script(script)


@router.delete("/{script_id}")
def delete_script(
    script_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    script = db.get(Script, script_id)
    if not script or script.user_id != user.id:
        raise HTTPException(status_code=404, detail="Script not found.")
    db.delete(script)
    db.commit()
    return {"deleted": True, "id": script_id}
