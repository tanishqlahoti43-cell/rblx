from __future__ import annotations

import math
import random
import struct
import wave
from pathlib import Path
from sqlalchemy.orm import Session

from app.models import AudioAsset, CharacterPreset, Template, VoicePreset
from app.storage import storage


def _write_wav(path: Path, samples: list[float], sample_rate: int = 22050) -> float:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for s in samples:
            clamped = max(-0.98, min(0.98, s))
            frames.extend(struct.pack("<h", int(clamped * 32767)))
        wf.writeframes(bytes(frames))
    return round(len(samples) / sample_rate, 2)


def _synth_bgm(kind: str, duration_sec: float = 24.0, sr: int = 22050) -> list[float]:
    n = int(duration_sec * sr)
    out = [0.0] * n
    if kind == "upbeat":
        notes = [261.63, 329.63, 392.00, 523.25, 392.00, 329.63, 293.66, 392.00]
        step = int(0.25 * sr)
        for i in range(n):
            t = i / sr
            idx = (i // step) % len(notes)
            local_t = (i % step) / step
            env = math.exp(-4.5 * local_t)
            mel = 0.25 * env * (math.sin(2 * math.pi * notes[idx] * t) + 0.3 * math.sin(4 * math.pi * notes[idx] * t))
            bass = 0.16 * math.sin(2 * math.pi * (notes[idx] / 2.0) * t) * (1.0 - 0.4 * local_t)
            out[i] = mel + bass
    elif kind == "horror":
        rng = random.Random(42)
        for i in range(n):
            t = i / sr
            drone = 0.22 * math.sin(2 * math.pi * 55.0 * t) + 0.15 * math.sin(2 * math.pi * 58.2 * t)
            bell = 0.0
            if (i % (sr * 4)) < int(sr * 1.8):
                bt = (i % (sr * 4)) / sr
                bell = 0.18 * math.exp(-2.2 * bt) * math.sin(2 * math.pi * 622.25 * t)
            air = 0.03 * (rng.random() * 2 - 1)
            out[i] = drone + bell + air
    elif kind == "news":
        notes = [220.0, 220.0, 293.66, 329.63, 220.0, 261.63, 329.63, 440.0]
        step = int(0.20 * sr)
        for i in range(n):
            t = i / sr
            idx = (i // step) % len(notes)
            local_t = (i % step) / step
            env = math.exp(-6.0 * local_t)
            pulse = 0.28 * env * math.sin(2 * math.pi * notes[idx] * t)
            sub = 0.14 * math.sin(2 * math.pi * 110.0 * t)
            out[i] = pulse + sub
    elif kind == "cinematic":
        chords = [
            (220.0, 261.63, 329.63),
            (174.61, 220.0, 261.63),
            (196.00, 246.94, 293.66),
            (164.81, 196.00, 246.94),
        ]
        bar = int(3.0 * sr)
        for i in range(n):
            t = i / sr
            c = chords[(i // bar) % len(chords)]
            fade = min(1.0, (i % bar) / (0.3 * sr))
            pad = sum(0.11 * math.sin(2 * math.pi * f * t) for f in c) * fade
            out[i] = pad
    else:  # funny
        notes = [392.0, 440.0, 523.25, 392.0, 659.25, 587.33, 523.25, 440.0]
        step = int(0.18 * sr)
        for i in range(n):
            t = i / sr
            idx = (i // step) % len(notes)
            local_t = (i % step) / step
            env = math.exp(-7.0 * local_t)
            out[i] = 0.30 * env * (1 if math.sin(2 * math.pi * notes[idx] * t) > 0 else -1) * 0.5
    return out


def _synth_sfx(kind: str, sr: int = 22050) -> list[float]:
    if kind == "boom":
        n = int(1.1 * sr)
        return [
            0.75 * math.exp(-3.5 * (i / sr)) * math.sin(2 * math.pi * (95.0 - 55.0 * (i / n)) * (i / sr))
            for i in range(n)
        ]
    if kind == "whoosh":
        n = int(0.6 * sr)
        rng = random.Random(7)
        prev = 0.0
        out = []
        for i in range(n):
            p = i / n
            env = math.sin(math.pi * p)
            white = rng.random() * 2 - 1
            prev = 0.85 * prev + 0.15 * white
            out.append(0.6 * env * prev)
        return out
    if kind == "ding":
        n = int(0.75 * sr)
        return [
            0.45 * math.exp(-5.0 * (i / sr)) * (
                math.sin(2 * math.pi * 987.77 * (i / sr)) + 0.6 * math.sin(2 * math.pi * 1318.51 * (i / sr))
            )
            for i in range(n)
        ]
    if kind == "sting":
        n = int(1.3 * sr)
        return [
            0.45 * math.exp(-2.4 * (i / sr)) * (
                math.sin(2 * math.pi * 554.37 * (i / sr))
                + math.sin(2 * math.pi * 587.33 * (i / sr))
                + 0.5 * math.sin(2 * math.pi * 110.0 * (i / sr))
            )
            for i in range(n)
        ]
    # pop
    n = int(0.22 * sr)
    return [
        0.55 * math.exp(-14.0 * (i / sr)) * math.sin(2 * math.pi * (420.0 + 380.0 * (i / n)) * (i / sr))
        for i in range(n)
    ]


def seed_defaults(db: Session) -> None:
    if db.query(VoicePreset).count() == 0:
        voices = [
            VoicePreset(
                id="voice-narrator-energetic",
                name="Blox Narrator (Energetic)",
                provider="edge_tts",
                provider_voice_id="en-US-GuyNeural",
                gender="male",
                accent="en-US",
                style="energetic",
                default_speed=1.08,
                default_pitch="+4Hz",
                sample_text="Noob just bought a 1 dollar mystery box in Brookhaven, and what came out broke the entire server!",
                description="High-energy YouTube Shorts & story narrator.",
            ),
            VoicePreset(
                id="voice-hero-boy",
                name="Noob Hero (Friendly)",
                provider="edge_tts",
                provider_voice_id="en-US-AndrewNeural",
                gender="male",
                accent="en-US",
                style="funny",
                default_speed=1.05,
                default_pitch="+6Hz",
                sample_text="Wait, why is my starter house floating in the middle of the ocean?!",
                description="Playful Roblox protagonist voice for comedy and tycoons.",
            ),
            VoicePreset(
                id="voice-girl-roleplay",
                name="Brookhaven Star (Emma)",
                provider="edge_tts",
                provider_voice_id="en-US-EmmaNeural",
                gender="female",
                accent="en-US",
                style="dramatic",
                default_speed=1.02,
                default_pitch="+2Hz",
                sample_text="Everyone laughed at my avatar until I walked into the penthouse with a golden key.",
                description="Expressive female voice for Brookhaven roleplay and drama.",
            ),
            VoicePreset(
                id="voice-horror-whisper",
                name="Midnight Stalker (Horror)",
                provider="edge_tts",
                provider_voice_id="en-US-ChristopherNeural",
                gender="male",
                accent="en-US",
                style="scary",
                default_speed=0.90,
                default_pitch="-12Hz",
                sample_text="Do not turn around. The server says there is only one player online... but someone just knocked.",
                description="Deep eerie narration for Roblox horror and creepypasta.",
            ),
            VoicePreset(
                id="voice-news-anchor",
                name="BloxNews Anchor (Jenny)",
                provider="edge_tts",
                provider_voice_id="en-US-JennyNeural",
                gender="female",
                accent="en-US",
                style="serious",
                default_speed=1.04,
                default_pitch="+0Hz",
                sample_text="Breaking news from Brookhaven City: an unexplained vault heist has locked down downtown.",
                description="Crisp broadcast anchor voice for Roblox news videos.",
            ),
            VoicePreset(
                id="voice-villain-deep",
                name="Rich CEO / Villain",
                provider="edge_tts",
                provider_voice_id="en-GB-RyanNeural",
                gender="male",
                accent="en-GB",
                style="dramatic",
                default_speed=0.96,
                default_pitch="-8Hz",
                sample_text="You thought you could outbuild my mega-tycoon? Security, lock the gates.",
                description="Sophisticated antagonist and rich CEO voice.",
            ),
            VoicePreset(
                id="voice-commentator-fast",
                name="Obby Pro Commentator",
                provider="edge_tts",
                provider_voice_id="en-US-BrianNeural",
                gender="male",
                accent="en-US",
                style="energetic",
                default_speed=1.15,
                default_pitch="+2Hz",
                sample_text="Zero deaths on the laser tower? Watch this triple wall-hop clutch right here!",
                description="Fast-paced gameplay & challenge commentary voice.",
            ),
            VoicePreset(
                id="voice-local-offline-zira",
                name="Offline Studio Voice (Zira)",
                provider="local_sapi",
                provider_voice_id="Microsoft Zira Desktop",
                gender="female",
                accent="en-US",
                style="neutral",
                default_speed=1.0,
                default_pitch="+0Hz",
                sample_text="Offline Windows speech synthesizer ready with zero internet dependency.",
                description="Guaranteed offline Windows SAPI female voice.",
            ),
            VoicePreset(
                id="voice-local-offline-hazel",
                name="Offline Studio Voice (Hazel)",
                provider="local_sapi",
                provider_voice_id="Microsoft Hazel Desktop",
                gender="female",
                accent="en-GB",
                style="serious",
                default_speed=1.0,
                default_pitch="+0Hz",
                sample_text="Offline British narrator voice for local Roblox video rendering.",
                description="Guaranteed offline Windows SAPI British voice.",
            ),
        ]
        db.add_all(voices)

    if db.query(CharacterPreset).count() == 0:
        characters = [
            CharacterPreset(
                id="char-noob",
                name="Noob",
                role="Underdog Protagonist",
                appearance_json={"skin": "#F7D348", "shirt": "#2563EB", "pants": "#22C55E", "accessory": "cap", "expression": "surprised"},
                default_voice_preset_id="voice-hero-boy",
                backstory="Classic underdog player who always stumbles into crazy secrets.",
            ),
            CharacterPreset(
                id="char-ceo",
                name="Rich CEO",
                role="Rival / Millionaire",
                appearance_json={"skin": "#F3C6A5", "shirt": "#1E1B4B", "pants": "#0F172A", "accessory": "crown", "expression": "smug"},
                default_voice_preset_id="voice-villain-deep",
                backstory="Owns every penthouse in Brookhaven until someone outsmarts him.",
            ),
            CharacterPreset(
                id="char-reporter",
                name="BloxNews Anchor",
                role="News Broadcaster",
                appearance_json={"skin": "#E8B49A", "shirt": "#DC2626", "pants": "#1E293B", "accessory": "mic", "expression": "serious"},
                default_voice_preset_id="voice-news-anchor",
                backstory="Reports live from breaking Roblox world events.",
            ),
            CharacterPreset(
                id="char-stalker",
                name="Shadow Player",
                role="Horror Entity",
                appearance_json={"skin": "#334155", "shirt": "#09090B", "pants": "#020617", "accessory": "glow_eyes", "expression": "scary"},
                default_voice_preset_id="voice-horror-whisper",
                backstory="Mysterious glitching figure seen in abandoned servers at 3 AM.",
            ),
            CharacterPreset(
                id="char-emma",
                name="Emma",
                role="Brookhaven Resident",
                appearance_json={"skin": "#F5CBA7", "shirt": "#A855F7", "pants": "#3B82F6", "accessory": "headphones", "expression": "happy"},
                default_voice_preset_id="voice-girl-roleplay",
                backstory="Clever detective and best friend in Brookhaven roleplays.",
            ),
        ]
        db.add_all(characters)

    if db.query(AudioAsset).count() == 0:
        bgm_specs = [
            ("bgm-upbeat", "Upbeat Blox Pop", "bgm", "funny", "upbeat"),
            ("bgm-horror", "Midnight Horror Drone", "bgm", "horror", "horror"),
            ("bgm-news", "BloxNews Breaking Pulse", "bgm", "news", "news"),
            ("bgm-cinematic", "Cinematic Epic Rise", "bgm", "cinematic", "cinematic"),
            ("bgm-funny", "Cartoon Bounce Chase", "bgm", "funny", "funny"),
        ]
        for aid, name, kind, genre, synth_key in bgm_specs:
            rel = f"assets/{aid}.wav"
            dur = _write_wav(storage.safe_path(rel), _synth_bgm(synth_key))
            db.add(AudioAsset(id=aid, name=name, kind=kind, genre=genre, duration_sec=dur, file_path=rel))

        sfx_specs = [
            ("sfx-boom", "Dramatic Bass Boom", "sfx", "dramatic", "boom"),
            ("sfx-whoosh", "Scene Whoosh", "sfx", "transition", "whoosh"),
            ("sfx-ding", "Robux Coin Ding", "sfx", "funny", "ding"),
            ("sfx-sting", "Horror Jumpscare Sting", "sfx", "horror", "sting"),
            ("sfx-pop", "UI Chat Pop", "sfx", "funny", "pop"),
        ]
        for aid, name, kind, genre, synth_key in sfx_specs:
            rel = f"assets/{aid}.wav"
            dur = _write_wav(storage.safe_path(rel), _synth_sfx(synth_key))
            db.add(AudioAsset(id=aid, name=name, kind=kind, genre=genre, duration_sec=dur, file_path=rel))

    if db.query(Template).count() == 0:
        templates = [
            Template(
                id="tpl-brookhaven-funny",
                name="Brookhaven Funny Twist",
                category="funny",
                description="60-second comedy skit in Brookhaven with a wild ending.",
                prompt_template="Make a 60-second Roblox Brookhaven funny story where Noob accidentally buys the mayor's secret mansion for 1 coin.",
                default_style="roleplay",
                default_aspect_ratio="9:16",
                default_duration_sec=60,
                scenes_hint=6,
            ),
            Template(
                id="tpl-horror-twist",
                name="3AM Server Horror Story",
                category="horror",
                description="Spine-chilling Roblox horror story with an unexpected plot twist.",
                prompt_template="Create a Roblox horror story with unexpected twists about joining an empty Brookhaven server at 3 AM.",
                default_style="horror",
                default_aspect_ratio="9:16",
                default_duration_sec=75,
                scenes_hint=7,
            ),
            Template(
                id="tpl-millionaire",
                name="Zero to Millionaire Tycoon",
                category="dramatic",
                description="Inspiring rags-to-riches Roblox story with dramatic comeback.",
                prompt_template="Generate a Roblox story about a broke player becoming a millionaire overnight after discovering a hidden vault.",
                default_style="storytelling",
                default_aspect_ratio="9:16",
                default_duration_sec=65,
                scenes_hint=6,
            ),
            Template(
                id="tpl-bloxnews",
                name="BloxNews Breaking Report",
                category="news",
                description="Fast-paced Roblox news broadcast reporting a viral in-game event.",
                prompt_template="Make a Roblox news-style video covering the biggest bank vault mystery in Brookhaven.",
                default_style="news",
                default_aspect_ratio="16:9",
                default_duration_sec=60,
                scenes_hint=6,
            ),
            Template(
                id="tpl-gameplay-obby",
                name="Impossible Obby Commentary",
                category="gameplay",
                description="High-energy gameplay commentary over an extreme sky obby.",
                prompt_template="Create a Roblox gameplay video with commentary beating the impossible 500-stage neon obby.",
                default_style="gameplay",
                default_aspect_ratio="16:9",
                default_duration_sec=70,
                scenes_hint=6,
            ),
            Template(
                id="tpl-cinematic-10m",
                name="10-Minute Cinematic Lore",
                category="cinematic",
                description="Multi-act cinematic Roblox story built for long-form YouTube.",
                prompt_template="Create a 10-minute Roblox cinematic story about the forgotten guardian of the Blox Kingdom.",
                default_style="cinematic",
                default_aspect_ratio="16:9",
                default_duration_sec=600,
                scenes_hint=14,
            ),
        ]
        db.add_all(templates)

    db.commit()
