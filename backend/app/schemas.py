from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field


class UserRegister(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    username: str = Field(..., min_length=2, max_length=100)
    password: str = Field(..., min_length=6, max_length=128)


class UserLogin(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    id: str
    email: str
    username: str
    created_at: datetime

    model_config = {"from_attributes": True}


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ApiKeyUpsert(BaseModel):
    provider: str = Field(..., pattern="^(openai|gemini|elevenlabs|fal|replicate|ollama)$")
    api_key: str = Field(..., min_length=1)
    extra_config: dict[str, Any] = Field(default_factory=dict)
    is_enabled: bool = True


class ApiKeyOut(BaseModel):
    id: str
    provider: str
    key_hint: str
    extra_config: dict[str, Any]
    is_enabled: bool
    updated_at: datetime

    model_config = {"from_attributes": True}


class UserSettingsUpdate(BaseModel):
    default_llm_provider: Optional[str] = None
    default_visual_provider: Optional[str] = None
    default_tts_provider: Optional[str] = None
    default_aspect_ratio: Optional[str] = None
    max_concurrency: Optional[int] = Field(default=None, ge=1, le=8)
    max_retries: Optional[int] = Field(default=None, ge=0, le=10)
    auto_approve_paid: Optional[bool] = None
    autonomous_script_enabled: Optional[bool] = None
    autonomous_script_interval_sec: Optional[int] = Field(default=None, ge=15, le=86400)
    autonomous_script_topic: Optional[str] = None
    storage_quota_mb: Optional[int] = Field(default=None, ge=100, le=102400)


class ScriptGenerateRequest(BaseModel):
    prompt: str = Field(..., min_length=3, max_length=4000)
    genre: Optional[str] = None
    format_type: Optional[str] = None
    target_duration_sec: Optional[int] = Field(default=None, ge=10, le=1800)
    llm_provider: Optional[str] = None
    batch_count: int = Field(default=1, ge=1, le=100)
    save_to_library: bool = True


class ScriptTransformRequest(BaseModel):
    action: str = Field(..., pattern="^(regenerate|expand|shorten|rewrite)$")
    style_override: Optional[str] = None
    llm_provider: Optional[str] = None


class ScriptUpdate(BaseModel):
    title: Optional[str] = None
    genre: Optional[str] = None
    hook: Optional[str] = None
    plot_twist: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[list[str]] = None
    hashtags: Optional[list[str]] = None
    scenes_json: Optional[list[dict[str, Any]]] = None
    full_text: Optional[str] = None


class ProjectCreateRequest(BaseModel):
    prompt: str = Field(..., min_length=3, max_length=4000)
    title: Optional[str] = None
    script_id: Optional[str] = None
    genre: Optional[str] = None
    style: Optional[str] = None
    aspect_ratio: str = Field(default="9:16", pattern="^(9:16|16:9|1:1)$")
    target_duration_sec: Optional[int] = Field(default=None, ge=10, le=900)
    llm_provider: Optional[str] = None
    visual_provider: Optional[str] = None
    tts_provider: Optional[str] = None
    bgm_asset_id: Optional[str] = None
    subtitle_style: str = Field(default="bold_roblox")
    paid_approved: bool = False
    dialogue_override: Optional[str] = None


class SceneUpdateRequest(BaseModel):
    title: Optional[str] = None
    visual_prompt: Optional[str] = None
    camera_motion: Optional[str] = None
    environment: Optional[str] = None
    speaker: Optional[str] = None
    dialogue: Optional[str] = None
    emotion: Optional[str] = None
    voice_preset_id: Optional[str] = None
    voice_speed: Optional[float] = Field(default=None, ge=0.6, le=1.8)
    voice_volume: Optional[float] = Field(default=None, ge=0.0, le=2.0)
    sfx_asset_id: Optional[str] = None
    transition: Optional[str] = None
    duration_sec: Optional[float] = Field(default=None, ge=1.0, le=120.0)
    trim_start_sec: Optional[float] = Field(default=None, ge=0.0)
    trim_end_sec: Optional[float] = Field(default=None, ge=0.0)


class SceneReorderRequest(BaseModel):
    scene_ids: list[str]


class ProjectEditorUpdate(BaseModel):
    title: Optional[str] = None
    bgm_asset_id: Optional[str] = None
    bgm_volume: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    subtitle_style: Optional[str] = None
    aspect_ratio: Optional[str] = Field(default=None, pattern="^(9:16|16:9|1:1)$")


class ExportRequest(BaseModel):
    aspect_ratio: str = Field(default="9:16", pattern="^(9:16|16:9|1:1)$")


class VoiceTestRequest(BaseModel):
    voice_preset_id: str
    text: str = Field(..., min_length=1, max_length=500)
    speed: float = Field(default=1.0, ge=0.6, le=1.8)


class CharacterPresetCreate(BaseModel):
    name: str
    role: str = "Character"
    appearance_json: dict[str, Any] = Field(default_factory=dict)
    default_voice_preset_id: Optional[str] = None
    backstory: str = ""


class AgentRunRequest(BaseModel):
    instruction: str = Field(..., min_length=3, max_length=4000)
    mode: str = Field(default="single", pattern="^(single|batch)$")
    topics: list[str] = Field(default_factory=list)
    aspect_ratio: str = Field(default="9:16", pattern="^(9:16|16:9|1:1)$")
    llm_provider: Optional[str] = None
    visual_provider: Optional[str] = None
    tts_provider: Optional[str] = None
    paid_approved: bool = False


class ProjectOut(BaseModel):
    id: str
    title: str
    prompt: str
    script_id: Optional[str]
    genre: Optional[str]
    style: Optional[str]
    aspect_ratio: str
    target_duration_sec: Optional[int]
    llm_provider: Optional[str]
    visual_provider: Optional[str]
    tts_provider: Optional[str]
    bgm_asset_id: Optional[str]
    subtitle_style: str
    paid_approved: bool
    created_at: datetime
    updated_at: datetime
    user_id: str

    model_config = {"from_attributes": True}
