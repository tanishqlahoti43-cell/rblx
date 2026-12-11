from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ApiKey, User, UserSettings
from app.schemas import ApiKeyOut, ApiKeyUpsert, UserSettingsUpdate
from app.security import encrypt_api_key, get_current_user, mask_api_key
from app.storage import storage

router = APIRouter(prefix="/api/settings", tags=["settings"])


def _get_or_create_settings(db: Session, user_id: str) -> UserSettings:
    us = db.query(UserSettings).filter(UserSettings.user_id == user_id).first()
    if not us:
        us = UserSettings(user_id=user_id)
        db.add(us)
        db.commit()
        db.refresh(us)
    return us


@router.get("")
def get_settings(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    us = _get_or_create_settings(db, user.id)
    keys = db.query(ApiKey).filter(ApiKey.user_id == user.id).all()
    return {
        "settings": {
            "default_llm_provider": us.default_llm_provider,
            "default_visual_provider": us.default_visual_provider,
            "default_tts_provider": us.default_tts_provider,
            "default_aspect_ratio": us.default_aspect_ratio,
            "max_concurrency": us.max_concurrency,
            "max_retries": us.max_retries,
            "auto_approve_paid": us.auto_approve_paid,
            "autonomous_script_enabled": us.autonomous_script_enabled,
            "autonomous_script_interval_sec": us.autonomous_script_interval_sec,
            "autonomous_script_topic": us.autonomous_script_topic,
            "storage_quota_mb": us.storage_quota_mb,
        },
        "api_keys": [ApiKeyOut.model_validate(k).model_dump() for k in keys],
        "storage": storage.usage_stats(),
    }


@router.patch("")
def update_settings(
    payload: UserSettingsUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    us = _get_or_create_settings(db, user.id)
    for field in payload.model_fields_set:
        val = getattr(payload, field)
        if val is not None:
            setattr(us, field, val)
    db.commit()
    db.refresh(us)
    return {"updated": True}


@router.post("/api-keys", response_model=ApiKeyOut)
def upsert_api_key(
    payload: ApiKeyUpsert,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = (
        db.query(ApiKey)
        .filter(ApiKey.user_id == user.id, ApiKey.provider == payload.provider)
        .first()
    )
    encrypted = encrypt_api_key(payload.api_key.strip())
    hint = mask_api_key(payload.api_key.strip())
    if row:
        row.encrypted_key = encrypted
        row.key_hint = hint
        row.extra_config = payload.extra_config
        row.is_enabled = payload.is_enabled
    else:
        row = ApiKey(
            user_id=user.id,
            provider=payload.provider,
            encrypted_key=encrypted,
            key_hint=hint,
            extra_config=payload.extra_config,
            is_enabled=payload.is_enabled,
        )
        db.add(row)
    db.commit()
    db.refresh(row)
    return ApiKeyOut.model_validate(row)


@router.delete("/api-keys/{provider}")
def delete_api_key(
    provider: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = (
        db.query(ApiKey)
        .filter(ApiKey.user_id == user.id, ApiKey.provider == provider)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="API key not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True}


@router.post("/storage/cleanup")
def cleanup_storage(user: User = Depends(get_current_user)):
    removed = storage.cleanup_temp_exports(older_than_hours=0)
    return {"removed_files": removed, "storage": storage.usage_stats()}
