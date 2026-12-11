from __future__ import annotations

import uuid
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, VoicePreset
from app.providers.base import ProviderError
from app.providers.registry import build_tts_provider
from app.schemas import VoiceTestRequest
from app.security import get_current_user
from app.storage import storage

router = APIRouter(prefix="/api/voices", tags=["voices"])


@router.get("")
def list_voices(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(VoicePreset).order_by(VoicePreset.provider.asc(), VoicePreset.name.asc()).all()
    return [
        {
            "id": v.id,
            "name": v.name,
            "provider": v.provider,
            "provider_voice_id": v.provider_voice_id,
            "gender": v.gender,
            "accent": v.accent,
            "style": v.style,
            "default_speed": v.default_speed,
            "default_pitch": v.default_pitch,
            "sample_text": v.sample_text,
            "description": v.description,
        }
        for v in rows
    ]


@router.post("/test")
async def test_voice(
    payload: VoiceTestRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    vp = db.get(VoicePreset, payload.voice_preset_id)
    if not vp:
        raise HTTPException(status_code=404, detail="Voice preset not found.")
    out_base = storage.safe_path(f"voices/{user.id}_{uuid.uuid4().hex[:10]}")
    try:
        provider = build_tts_provider(db, user.id, vp.provider)
        res = await provider.synthesize(
            text=payload.text,
            voice_id=vp.provider_voice_id,
            output_path=out_base,
            speed=payload.speed,
            pitch=vp.default_pitch,
            emotion=vp.style,
        )
    except ProviderError as exc:
        if vp.provider == "edge_tts":
            res = await build_tts_provider(db, user.id, "local_sapi").synthesize(
                text=payload.text,
                voice_id="Microsoft Zira Desktop",
                output_path=out_base,
                speed=payload.speed,
            )
        else:
            raise HTTPException(status_code=400, detail=f"[{exc.provider}] {exc.message}")

    return {
        "audio_url": f"/api/voices/sample/{res.file_path.name}",
        "duration_sec": res.duration_sec,
        "provider_used": res.provider_used,
    }


@router.get("/sample/{filename}")
def stream_voice_sample(
    filename: str,
    user: User = Depends(get_current_user),
):
    if not filename.startswith(f"{user.id}_"):
        raise HTTPException(status_code=403, detail="Access denied to voice sample.")
    path = storage.resolve(f"voices/{filename}")
    if not path:
        raise HTTPException(status_code=404, detail="Voice sample not found.")
    media = "audio/mpeg" if path.suffix == ".mp3" else "audio/wav"
    return FileResponse(path, media_type=media)
