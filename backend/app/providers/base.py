from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional


class ProviderError(Exception):
    def __init__(
        self,
        provider: str,
        message: str,
        retryable: bool = True,
        requires_key: bool = False,
    ) -> None:
        super().__init__(message)
        self.provider = provider
        self.message = message
        self.retryable = retryable
        self.requires_key = requires_key


@dataclass
class ProviderInfo:
    id: str
    name: str
    category: str  # llm | visual | tts
    is_paid: bool
    requires_key: bool
    self_hosted: bool
    description: str
    quota_note: str
    status: str = "ready"  # ready | needs_key | offline | error
    status_detail: str = ""


@dataclass
class GeneratedSceneSpec:
    title: str
    visual_prompt: str
    camera_motion: str
    environment: str
    speaker: str
    dialogue: str
    emotion: str
    sfx_hint: str = ""
    transition: str = "fade"
    duration_sec: float = 5.0


@dataclass
class GeneratedScriptResult:
    title: str
    genre: str
    format_type: str
    target_duration_sec: int
    hook: str
    plot_twist: str
    description: str
    tags: list[str]
    hashtags: list[str]
    characters: list[dict[str, Any]]
    scenes: list[GeneratedSceneSpec]
    full_text: str
    provider_used: str
    units_used: float = 1.0
    estimated_cost_usd: float = 0.0


class LLMProvider(ABC):
    provider_id: str
    is_paid: bool = False

    @abstractmethod
    async def generate_script(
        self,
        prompt: str,
        genre: Optional[str] = None,
        format_type: Optional[str] = None,
        target_duration_sec: Optional[int] = None,
    ) -> GeneratedScriptResult:
        raise NotImplementedError

    @abstractmethod
    async def generate_batch_ideas(
        self,
        prompt: str,
        count: int,
        genre: Optional[str] = None,
    ) -> list[GeneratedScriptResult]:
        raise NotImplementedError

    @abstractmethod
    async def transform_script(
        self,
        script_data: dict[str, Any],
        action: str,
        style_override: Optional[str] = None,
    ) -> GeneratedScriptResult:
        raise NotImplementedError


@dataclass
class VisualAssetResult:
    file_path: Path
    is_video: bool
    width: int
    height: int
    provider_used: str
    units_used: float = 1.0
    estimated_cost_usd: float = 0.0


class VisualProvider(ABC):
    provider_id: str
    is_paid: bool = False

    @abstractmethod
    async def generate_scene_visual(
        self,
        scene: dict[str, Any],
        output_dir: Path,
        aspect_ratio: str,
        style: str,
        characters: list[dict[str, Any]] | None = None,
    ) -> VisualAssetResult:
        raise NotImplementedError


@dataclass
class TTSAudioResult:
    file_path: Path
    duration_sec: float
    provider_used: str
    units_used: float = 1.0
    estimated_cost_usd: float = 0.0
    extra: dict[str, Any] = field(default_factory=dict)


class TTSProvider(ABC):
    provider_id: str
    is_paid: bool = False

    @abstractmethod
    async def synthesize(
        self,
        text: str,
        voice_id: str,
        output_path: Path,
        speed: float = 1.0,
        pitch: str = "+0Hz",
        emotion: str = "neutral",
    ) -> TTSAudioResult:
        raise NotImplementedError
