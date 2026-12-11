from __future__ import annotations

import uuid
from pathlib import Path
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AudioAsset, CharacterPreset, Template, User
from app.providers.tts_providers import probe_audio_duration
from app.schemas import CharacterPresetCreate
from app.security import get_current_user
from app.storage import storage

router = APIRouter(prefix="/api/library", tags=["library"])


@router.get("/overview")
def library_overview(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    templates = db.query(Template).all()
    characters = (
        db.query(CharacterPreset)
        .filter((CharacterPreset.user_id == None) | (CharacterPreset.user_id == user.id))
        .all()
    )
    audio = (
        db.query(AudioAsset)
        .filter((AudioAsset.user_id == None) | (AudioAsset.user_id == user.id))
        .all()
    )
    return {
        "templates": [
            {
                "id": t.id,
                "name": t.name,
                "category": t.category,
                "description": t.description,
                "prompt_template": t.prompt_template,
                "default_style": t.default_style,
                "default_aspect_ratio": t.default_aspect_ratio,
                "default_duration_sec": t.default_duration_sec,
                "scenes_hint": t.scenes_hint,
            }
            for t in templates
        ],
        "characters": [
            {
                "id": c.id,
                "user_id": c.user_id,
                "name": c.name,
                "role": c.role,
                "appearance_json": c.appearance_json,
                "default_voice_preset_id": c.default_voice_preset_id,
                "backstory": c.backstory,
            }
            for c in characters
        ],
        "audio_assets": [
            {
                "id": a.id,
                "name": a.name,
                "kind": a.kind,
                "genre": a.genre,
                "duration_sec": a.duration_sec,
                "license_info": a.license_info,
            }
            for a in audio
        ],
        "storage": storage.usage_stats(),
    }


@router.post("/characters")
def create_character(
    payload: CharacterPresetCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = CharacterPreset(
        user_id=user.id,
        name=payload.name.strip(),
        role=payload.role.strip(),
        appearance_json=payload.appearance_json,
        default_voice_preset_id=payload.default_voice_preset_id,
        backstory=payload.backstory,
    )
    db.add(c)
    db.commit()
    db.refresh(c)
    return {
        "id": c.id,
        "name": c.name,
        "role": c.role,
        "appearance_json": c.appearance_json,
        "default_voice_preset_id": c.default_voice_preset_id,
        "backstory": c.backstory,
    }


@router.delete("/characters/{char_id}")
def delete_character(
    char_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = db.get(CharacterPreset, char_id)
    if not c or c.user_id != user.id:
        raise HTTPException(status_code=404, detail="Custom character not found.")
    db.delete(c)
    db.commit()
    return {"deleted": True}


@router.post("/audio/upload")
async def upload_audio_asset(
    name: str = Form(...),
    kind: str = Form("bgm"),
    genre: str = Form("custom"),
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ext = Path(file.filename or "audio.wav").suffix.lower()
    if ext not in (".wav", ".mp3", ".ogg", ".m4a"):
        raise HTTPException(status_code=400, detail="Only .wav, .mp3, .ogg, .m4a audio files are allowed.")
    data = await file.read()
    if len(data) > 25 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Uploaded audio exceeds 25 MB limit.")
    rel = f"uploads/{user.id}_{uuid.uuid4().hex[:10]}{ext}"
    storage.save_bytes(rel, data)
    abs_path = storage.safe_path(rel)
    dur = probe_audio_duration(abs_path)
    asset = AudioAsset(
        user_id=user.id,
        name=name.strip(),
        kind="sfx" if kind == "sfx" else "bgm",
        genre=genre.strip(),
        duration_sec=dur,
        file_path=rel,
        license_info="User Uploaded Audio (User confirms rights/licensing)",
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return {
        "id": asset.id,
        "name": asset.name,
        "kind": asset.kind,
        "genre": asset.genre,
        "duration_sec": asset.duration_sec,
        "license_info": asset.license_info,
    }


@router.get("/audio/{asset_id}/stream")
def stream_audio_asset(
    asset_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    asset = db.get(AudioAsset, asset_id)
    if not asset or (asset.user_id is not None and asset.user_id != user.id):
        raise HTTPException(status_code=404, detail="Audio asset not found.")
    path = storage.resolve(asset.file_path)
    if not path:
        raise HTTPException(status_code=404, detail="Audio file missing from storage.")
    media = "audio/mpeg" if path.suffix.lower() == ".mp3" else "audio/wav"
    return FileResponse(path, media_type=media)
