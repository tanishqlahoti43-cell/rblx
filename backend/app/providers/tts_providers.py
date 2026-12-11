from __future__ import annotations

import asyncio
import subprocess
import wave
from pathlib import Path

import edge_tts
import httpx
import imageio_ffmpeg

from app.providers.base import ProviderError, TTSAudioResult, TTSProvider


def probe_audio_duration(path: Path) -> float:
    if path.suffix.lower() == ".wav":
        try:
            with wave.open(str(path), "rb") as wf:
                frames = wf.getnframes()
                rate = wf.getframerate()
                if rate > 0:
                    return round(frames / rate, 2)
        except Exception:
            pass
    # Fallback using ffmpeg probe output
    try:
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        proc = subprocess.run(
            [ffmpeg, "-i", str(path)],
            capture_output=True,
            text=True,
            timeout=15,
        )
        for line in proc.stderr.splitlines():
            if "Duration:" in line:
                part = line.split("Duration:")[1].split(",")[0].strip()
                h, m, s = part.split(":")
                return round(int(h) * 3600 + int(m) * 60 + float(s), 2)
    except Exception:
        pass
    return 4.0


class EdgeTTSProvider(TTSProvider):
    provider_id = "edge_tts"
    is_paid = False

    async def synthesize(
        self,
        text: str,
        voice_id: str,
        output_path: Path,
        speed: float = 1.0,
        pitch: str = "+0Hz",
        emotion: str = "neutral",
    ) -> TTSAudioResult:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        mp3_path = output_path.with_suffix(".mp3")
        rate_pct = int((speed - 1.0) * 100)
        rate_str = f"{rate_pct:+d}%"
        selected_voice = voice_id if "-" in voice_id else "en-US-GuyNeural"
        try:
            comm = edge_tts.Communicate(
                text=text,
                voice=selected_voice,
                rate=rate_str,
                pitch=pitch or "+0Hz",
            )
            await comm.save(str(mp3_path))
            if not mp3_path.exists() or mp3_path.stat().st_size < 100:
                raise ProviderError(self.provider_id, "Edge TTS generated an empty audio file.")
            dur = probe_audio_duration(mp3_path)
            return TTSAudioResult(
                file_path=mp3_path,
                duration_sec=max(1.5, dur),
                provider_used=self.provider_id,
                units_used=len(text),
                estimated_cost_usd=0.0,
            )
        except ProviderError:
            raise
        except Exception as exc:
            raise ProviderError(
                self.provider_id,
                f"Edge TTS synthesis failed: {exc}",
                retryable=True,
            )


class LocalSAPITTSProvider(TTSProvider):
    """Offline Windows System.Speech synthesis to WAV."""

    provider_id = "local_sapi"
    is_paid = False

    async def synthesize(
        self,
        text: str,
        voice_id: str,
        output_path: Path,
        speed: float = 1.0,
        pitch: str = "+0Hz",
        emotion: str = "neutral",
    ) -> TTSAudioResult:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        wav_path = output_path.with_suffix(".wav")
        rate_val = max(-8, min(8, int((speed - 1.0) * 8)))
        clean_text = text.replace('"', "'").replace("\n", " ")
        voice_select = ""
        if voice_id and "Microsoft" in voice_id:
            v_escaped = voice_id.replace("'", "''")
            voice_select = f"try {{ $synth.SelectVoice('{v_escaped}') }} catch {{}};"

        ps_script = (
            "Add-Type -AssemblyName System.Speech; "
            "$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            f"{voice_select} "
            f"$synth.Rate = {rate_val}; "
            f"$synth.SetOutputToWaveFile('{str(wav_path).replace(chr(39), chr(39)*2)}'); "
            f"$synth.Speak('{clean_text.replace(chr(39), chr(39)*2)}'); "
            "$synth.Dispose();"
        )

        def _run():
            return subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_script],
                capture_output=True,
                text=True,
                timeout=30,
            )

        proc = await asyncio.to_thread(_run)
        if proc.returncode != 0 or not wav_path.exists() or wav_path.stat().st_size < 100:
            raise ProviderError(
                self.provider_id,
                f"Local Windows SAPI TTS failed: {proc.stderr.strip() or 'Unknown error'}",
                retryable=False,
            )
        dur = probe_audio_duration(wav_path)
        return TTSAudioResult(
            file_path=wav_path,
            duration_sec=max(1.5, dur),
            provider_used=self.provider_id,
            units_used=len(text),
            estimated_cost_usd=0.0,
        )


class OpenAITTSProvider(TTSProvider):
    provider_id = "openai_tts"
    is_paid = True

    def __init__(self, api_key: str, model: str = "tts-1") -> None:
        self.api_key = api_key
        self.model = model

    async def synthesize(
        self,
        text: str,
        voice_id: str,
        output_path: Path,
        speed: float = 1.0,
        pitch: str = "+0Hz",
        emotion: str = "neutral",
    ) -> TTSAudioResult:
        if not self.api_key:
            raise ProviderError(self.provider_id, "OpenAI API key is not configured.", retryable=False, requires_key=True)
        valid_voices = {"alloy", "echo", "fable", "onyx", "nova", "shimmer"}
        chosen = voice_id if voice_id in valid_voices else "onyx"
        mp3_path = output_path.with_suffix(".mp3")
        mp3_path.parent.mkdir(parents=True, exist_ok=True)
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                "https://api.openai.com/v1/audio/speech",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={"model": self.model, "input": text, "voice": chosen, "speed": max(0.25, min(4.0, speed))},
            )
        if resp.status_code >= 400:
            raise ProviderError(self.provider_id, f"OpenAI TTS error ({resp.status_code}): {resp.text[:300]}")
        mp3_path.write_bytes(resp.content)
        dur = probe_audio_duration(mp3_path)
        return TTSAudioResult(
            file_path=mp3_path,
            duration_sec=max(1.5, dur),
            provider_used=self.provider_id,
            units_used=len(text),
            estimated_cost_usd=round(len(text) * 0.000015, 5),
        )


class ElevenLabsTTSProvider(TTSProvider):
    provider_id = "elevenlabs"
    is_paid = True

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    async def synthesize(
        self,
        text: str,
        voice_id: str,
        output_path: Path,
        speed: float = 1.0,
        pitch: str = "+0Hz",
        emotion: str = "neutral",
    ) -> TTSAudioResult:
        if not self.api_key:
            raise ProviderError(self.provider_id, "ElevenLabs API key is not configured.", retryable=False, requires_key=True)
        vid = voice_id if len(voice_id) > 12 and "-" not in voice_id else "21m00Tcm4TlvDq8ikWAM"
        mp3_path = output_path.with_suffix(".mp3")
        mp3_path.parent.mkdir(parents=True, exist_ok=True)
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                f"https://api.elevenlabs.io/v1/text-to-speech/{vid}",
                headers={"xi-api-key": self.api_key, "Content-Type": "application/json"},
                json={"text": text, "model_id": "eleven_multilingual_v2"},
            )
        if resp.status_code >= 400:
            raise ProviderError(self.provider_id, f"ElevenLabs error ({resp.status_code}): {resp.text[:300]}")
        mp3_path.write_bytes(resp.content)
        dur = probe_audio_duration(mp3_path)
        return TTSAudioResult(
            file_path=mp3_path,
            duration_sec=max(1.5, dur),
            provider_used=self.provider_id,
            units_used=len(text),
            estimated_cost_usd=round(len(text) * 0.00018, 5),
        )
