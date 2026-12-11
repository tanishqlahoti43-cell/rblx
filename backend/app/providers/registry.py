from __future__ import annotations

from typing import Optional
import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.models import ApiKey
from app.providers.base import LLMProvider, ProviderError, ProviderInfo, TTSProvider, VisualProvider
from app.providers.llm_providers import (
    GeminiLLMProvider,
    LocalStoryEngine,
    OllamaLLMProvider,
    OpenAILLMProvider,
)
from app.providers.tts_providers import (
    EdgeTTSProvider,
    ElevenLabsTTSProvider,
    LocalSAPITTSProvider,
    OpenAITTSProvider,
)
from app.providers.visual_providers import (
    FalVideoProvider,
    GeminiImagenProvider,
    LocalRoblox25DRenderer,
    OpenAIImageProvider,
    ReplicateProvider,
)
from app.security import decrypt_api_key


def get_user_api_key(db: Session, user_id: str, provider: str) -> tuple[str, dict]:
    row = (
        db.query(ApiKey)
        .filter(ApiKey.user_id == user_id, ApiKey.provider == provider, ApiKey.is_enabled == True)
        .first()
    )
    if row:
        return decrypt_api_key(row.encrypted_key), dict(row.extra_config or {})

    env_map = {
        "openai": settings.OPENAI_API_KEY,
        "gemini": settings.GEMINI_API_KEY,
        "elevenlabs": settings.ELEVENLABS_API_KEY,
        "fal": settings.FAL_API_KEY,
        "replicate": settings.REPLICATE_API_TOKEN,
        "ollama": settings.OLLAMA_BASE_URL,
    }
    return env_map.get(provider, ""), {}


def is_paid_provider(provider_id: str) -> bool:
    return provider_id in {
        "openai",
        "gemini",
        "openai_image",
        "gemini_imagen",
        "fal_video",
        "replicate",
        "openai_tts",
        "elevenlabs",
    }


def build_llm_provider(db: Session, user_id: str, provider_id: str) -> LLMProvider:
    if provider_id == "local_story_engine":
        return LocalStoryEngine()
    if provider_id == "ollama":
        url, cfg = get_user_api_key(db, user_id, "ollama")
        return OllamaLLMProvider(base_url=cfg.get("base_url") or url or settings.OLLAMA_BASE_URL, model=cfg.get("model") or "llama3.1")
    if provider_id == "openai":
        key, cfg = get_user_api_key(db, user_id, "openai")
        return OpenAILLMProvider(api_key=key, model=cfg.get("model") or "gpt-4o-mini")
    if provider_id == "gemini":
        key, cfg = get_user_api_key(db, user_id, "gemini")
        return GeminiLLMProvider(api_key=key, model=cfg.get("model") or "gemini-2.5-flash")
    raise ProviderError(provider_id, f"Unknown LLM provider: {provider_id}", retryable=False)


def build_visual_provider(db: Session, user_id: str, provider_id: str) -> VisualProvider:
    if provider_id == "local_roblox_25d":
        return LocalRoblox25DRenderer()
    if provider_id == "openai_image":
        key, _ = get_user_api_key(db, user_id, "openai")
        return OpenAIImageProvider(api_key=key)
    if provider_id == "gemini_imagen":
        key, _ = get_user_api_key(db, user_id, "gemini")
        return GeminiImagenProvider(api_key=key)
    if provider_id == "fal_video":
        key, _ = get_user_api_key(db, user_id, "fal")
        return FalVideoProvider(api_key=key)
    if provider_id == "replicate":
        key, _ = get_user_api_key(db, user_id, "replicate")
        return ReplicateProvider(api_key=key)
    raise ProviderError(provider_id, f"Unknown visual provider: {provider_id}", retryable=False)


def build_tts_provider(db: Session, user_id: str, provider_id: str) -> TTSProvider:
    if provider_id == "edge_tts":
        return EdgeTTSProvider()
    if provider_id == "local_sapi":
        return LocalSAPITTSProvider()
    if provider_id == "openai_tts":
        key, _ = get_user_api_key(db, user_id, "openai")
        return OpenAITTSProvider(api_key=key)
    if provider_id == "elevenlabs":
        key, _ = get_user_api_key(db, user_id, "elevenlabs")
        return ElevenLabsTTSProvider(api_key=key)
    raise ProviderError(provider_id, f"Unknown TTS provider: {provider_id}", retryable=False)


async def list_provider_statuses(db: Session, user_id: str) -> list[ProviderInfo]:
    openai_key, _ = get_user_api_key(db, user_id, "openai")
    gemini_key, _ = get_user_api_key(db, user_id, "gemini")
    eleven_key, _ = get_user_api_key(db, user_id, "elevenlabs")
    fal_key, _ = get_user_api_key(db, user_id, "fal")
    rep_key, _ = get_user_api_key(db, user_id, "replicate")
    ollama_url, ollama_cfg = get_user_api_key(db, user_id, "ollama")
    ollama_endpoint = (ollama_cfg.get("base_url") or ollama_url or settings.OLLAMA_BASE_URL).rstrip("/")

    ollama_status = "offline"
    ollama_detail = f"Not reachable at {ollama_endpoint}"
    try:
        async with httpx.AsyncClient(timeout=1.5) as client:
            r = await client.get(f"{ollama_endpoint}/api/tags")
            if r.status_code == 200:
                models = [m.get("name") for m in r.json().get("models", [])]
                ollama_status = "ready"
                ollama_detail = f"Online ({len(models)} local models)"
    except Exception:
        pass

    return [
        # LLM
        ProviderInfo(
            id="local_story_engine",
            name="Roblox Story Engine (Local)",
            category="llm",
            is_paid=False,
            requires_key=False,
            self_hosted=True,
            description="Built-in local scriptwriter with Brookhaven, Horror, Tycoon, News, and Obby story architectures.",
            quota_note="Local CPU — no API rate limits",
            status="ready",
            status_detail="Active (Zero-cost local engine)",
        ),
        ProviderInfo(
            id="ollama",
            name="Ollama Self-Hosted LLM",
            category="llm",
            is_paid=False,
            requires_key=False,
            self_hosted=True,
            description="Run Llama 3.1, Qwen, or Mistral locally via Ollama REST API.",
            quota_note="Bound by local GPU/RAM",
            status=ollama_status,
            status_detail=ollama_detail,
        ),
        ProviderInfo(
            id="openai",
            name="OpenAI GPT-4o Mini",
            category="llm",
            is_paid=True,
            requires_key=True,
            self_hosted=False,
            description="Cloud JSON-mode scriptwriting with multi-character comedy and plot twists.",
            quota_note="Subject to OpenAI tier RPM/TPM & billing",
            status="ready" if openai_key else "needs_key",
            status_detail="API key configured" if openai_key else "Add OpenAI API key in Settings",
        ),
        ProviderInfo(
            id="gemini",
            name="Google Gemini 2.5 Flash",
            category="llm",
            is_paid=True,
            requires_key=True,
            self_hosted=False,
            description="High-speed Gemini script generation and scene planning.",
            quota_note="Subject to Gemini API quota",
            status="ready" if gemini_key else "needs_key",
            status_detail="API key configured" if gemini_key else "Add Gemini API key in Settings",
        ),
        # Visual
        ProviderInfo(
            id="local_roblox_25d",
            name="Roblox 2.5D Scene Compositor (Local)",
            category="visual",
            is_paid=False,
            requires_key=False,
            self_hosted=True,
            description="Procedural 2.5D blocky avatar & Brookhaven/Horror/Obby/News environment renderer + FFmpeg motion.",
            quota_note="Local CPU/FFmpeg render time (~1-2s per scene)",
            status="ready",
            status_detail="Active (Built-in Pillow + FFmpeg renderer)",
        ),
        ProviderInfo(
            id="openai_image",
            name="OpenAI gpt-image-1",
            category="visual",
            is_paid=True,
            requires_key=True,
            self_hosted=False,
            description="High-detail 3D stylized game scene generation.",
            quota_note="~$0.04/scene; OpenAI image rate limits",
            status="ready" if openai_key else "needs_key",
            status_detail="API key configured" if openai_key else "Add OpenAI API key in Settings",
        ),
        ProviderInfo(
            id="gemini_imagen",
            name="Google Imagen 3",
            category="visual",
            is_paid=True,
            requires_key=True,
            self_hosted=False,
            description="Photorealistic or 3D stylized scene generation via Gemini API.",
            quota_note="~$0.03/scene; Gemini Imagen quota",
            status="ready" if gemini_key else "needs_key",
            status_detail="API key configured" if gemini_key else "Add Gemini API key in Settings",
        ),
        ProviderInfo(
            id="fal_video",
            name="Fal.ai Visual Generator",
            category="visual",
            is_paid=True,
            requires_key=True,
            self_hosted=False,
            description="Fast cloud diffusion visual generation adapter.",
            quota_note="~$0.015/scene; Fal credits required",
            status="ready" if fal_key else "needs_key",
            status_detail="API key configured" if fal_key else "Add Fal.ai key in Settings",
        ),
        ProviderInfo(
            id="replicate",
            name="Replicate Video Adapter",
            category="visual",
            is_paid=True,
            requires_key=True,
            self_hosted=False,
            description="Extensible adapter for Replicate video/image models.",
            quota_note="Pay-per-second cloud GPU",
            status="ready" if rep_key else "needs_key",
            status_detail="Token configured" if rep_key else "Add Replicate token in Settings",
        ),
        # TTS
        ProviderInfo(
            id="edge_tts",
            name="Edge Neural TTS",
            category="tts",
            is_paid=False,
            requires_key=False,
            self_hosted=False,
            description="Expressive neural male/female voices with speed and pitch control.",
            quota_note="Requires internet access; subject to service availability",
            status="ready",
            status_detail="Active (Neural TTS)",
        ),
        ProviderInfo(
            id="local_sapi",
            name="Windows Offline SAPI TTS",
            category="tts",
            is_paid=False,
            requires_key=False,
            self_hosted=True,
            description="100% offline Windows speech synthesis fallback.",
            quota_note="Local CPU — zero network dependency",
            status="ready",
            status_detail="Active (Offline SAPI)",
        ),
        ProviderInfo(
            id="openai_tts",
            name="OpenAI TTS-1",
            category="tts",
            is_paid=True,
            requires_key=True,
            self_hosted=False,
            description="Studio-grade neural narration voices.",
            quota_note="$0.015 / 1K chars",
            status="ready" if openai_key else "needs_key",
            status_detail="API key configured" if openai_key else "Add OpenAI API key in Settings",
        ),
        ProviderInfo(
            id="elevenlabs",
            name="ElevenLabs Voice AI",
            category="tts",
            is_paid=True,
            requires_key=True,
            self_hosted=False,
            description="Ultra-expressive character voice synthesis.",
            quota_note="Character quota based on ElevenLabs plan",
            status="ready" if eleven_key else "needs_key",
            status_detail="API key configured" if eleven_key else "Add ElevenLabs key in Settings",
        ),
    ]
