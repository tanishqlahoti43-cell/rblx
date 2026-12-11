from __future__ import annotations

import json
import random
import re
from typing import Any, Optional

import httpx

from app.providers.base import (
    GeneratedSceneSpec,
    GeneratedScriptResult,
    LLMProvider,
    ProviderError,
)


def detect_prompt_intent(
    prompt: str,
    genre: Optional[str] = None,
    format_type: Optional[str] = None,
    target_duration_sec: Optional[int] = None,
) -> tuple[str, str, int]:
    low = prompt.lower()

    detected_genre = genre
    if not detected_genre:
        if any(w in low for w in ("horror", "scary", "3am", "3 am", "haunted", "monster", "creepy", "stalker")):
            detected_genre = "horror"
        elif any(w in low for w in ("news", "breaking", "report", "bloxnews", "broadcast")):
            detected_genre = "news"
        elif any(w in low for w in ("millionaire", "rich", "billionaire", "broke", "tycoon", "bank", "vault")):
            detected_genre = "dramatic"
        elif any(w in low for w in ("obby", "gameplay", "commentary", "speedrun", "clutch", "tower")):
            detected_genre = "gameplay"
        elif any(w in low for w in ("learn", "tutorial", "explain", "how to", "educational", "guide")):
            detected_genre = "educational"
        elif any(w in low for w in ("mystery", "detective", "secret", "clue", "disappear")):
            detected_genre = "mystery"
        elif any(w in low for w in ("action", "battle", "raid", "boss", "fight")):
            detected_genre = "action"
        elif any(w in low for w in ("sad", "emotional", "cry", "friendship", "promise")):
            detected_genre = "emotional"
        else:
            detected_genre = "funny"

    detected_format = format_type
    if not detected_format:
        if "news" in detected_genre:
            detected_format = "news"
        elif "gameplay" in detected_genre:
            detected_format = "gameplay"
        elif any(w in low for w in ("10-min", "10 min", "ten min", "cinematic", "movie", "long")):
            detected_format = "cinematic"
        elif any(w in low for w in ("short", "60-sec", "60 sec", "30 sec", "tiktok", "reel")):
            detected_format = "shorts"
        else:
            detected_format = "shorts"

    detected_dur = target_duration_sec
    if not detected_dur:
        m_min = re.search(r"(\d+)\s*-?\s*(?:minute|min)\b", low)
        m_sec = re.search(r"(\d+)\s*-?\s*(?:second|sec)\b", low)
        if m_min:
            detected_dur = max(30, min(900, int(m_min.group(1)) * 60))
        elif m_sec:
            detected_dur = max(15, min(300, int(m_sec.group(1))))
        elif detected_format == "cinematic":
            detected_dur = 180
        else:
            detected_dur = 60

    return detected_genre, detected_format, detected_dur


def _parse_json_script(
    raw: dict[str, Any],
    prompt: str,
    genre: str,
    format_type: str,
    target_duration_sec: int,
    provider_id: str,
    units: float = 1.0,
    cost: float = 0.0,
) -> GeneratedScriptResult:
    scenes_raw = raw.get("scenes") or []
    scenes: list[GeneratedSceneSpec] = []
    for i, s in enumerate(scenes_raw):
        scenes.append(
            GeneratedSceneSpec(
                title=str(s.get("title") or f"Scene {i + 1}"),
                visual_prompt=str(s.get("visual_prompt") or prompt),
                camera_motion=str(s.get("camera_motion") or "zoom_in"),
                environment=str(s.get("environment") or "brookhaven_street"),
                speaker=str(s.get("speaker") or "Narrator"),
                dialogue=str(s.get("dialogue") or "..."),
                emotion=str(s.get("emotion") or "energetic"),
                sfx_hint=str(s.get("sfx_hint") or ""),
                transition=str(s.get("transition") or "fade"),
                duration_sec=float(s.get("duration_sec") or 6.0),
            )
        )
    if not scenes:
        raise ProviderError(provider_id, "LLM returned zero scenes in script JSON.")

    full_text = "\n\n".join(
        f"[Scene {i + 1}: {sc.title} | {sc.environment}]\n{sc.speaker} ({sc.emotion}): \"{sc.dialogue}\"\nVisual: {sc.visual_prompt}"
        for i, sc in enumerate(scenes)
    )

    return GeneratedScriptResult(
        title=str(raw.get("title") or prompt[:80]),
        genre=str(raw.get("genre") or genre),
        format_type=str(raw.get("format_type") or format_type),
        target_duration_sec=int(raw.get("target_duration_sec") or target_duration_sec),
        hook=str(raw.get("hook") or scenes[0].dialogue),
        plot_twist=str(raw.get("plot_twist") or "Wait until the final reveal."),
        description=str(raw.get("description") or f"Roblox AI story: {prompt}"),
        tags=[str(t) for t in (raw.get("tags") or ["roblox", "brookhaven", genre])],
        hashtags=[str(h) for h in (raw.get("hashtags") or ["#roblox", "#robloxstory", f"#{genre}"])],
        characters=list(raw.get("characters") or []),
        scenes=scenes,
        full_text=full_text,
        provider_used=provider_id,
        units_used=units,
        estimated_cost_usd=cost,
    )


class LocalStoryEngine(LLMProvider):
    """Built-in deterministic + creative Roblox scriptwriter that runs 100% locally with zero API keys."""

    provider_id = "local_story_engine"
    is_paid = False

    _ARCHETYPES = {
        "horror": {
            "env_seq": ["forest_night", "brookhaven_street", "horror_hallway", "horror_hallway", "city_bank", "horror_hallway"],
            "emotions": ["scary", "scary", "dramatic", "scary", "dramatic", "scary"],
            "sfx": ["sfx-sting", "sfx-whoosh", "sfx-boom", "sfx-sting", "sfx-whoosh", "sfx-boom"],
            "chars": [
                {"name": "Narrator", "role": "Narrator", "voice_hint": "voice-horror-whisper"},
                {"name": "Noob", "role": "Player", "voice_hint": "voice-hero-boy"},
                {"name": "Shadow Player", "role": "Entity", "voice_hint": "voice-horror-whisper"},
            ],
        },
        "news": {
            "env_seq": ["news_studio", "brookhaven_street", "city_bank", "news_studio", "brookhaven_mansion", "news_studio"],
            "emotions": ["serious", "energetic", "dramatic", "serious", "funny", "serious"],
            "sfx": ["sfx-boom", "sfx-whoosh", "sfx-ding", "sfx-pop", "sfx-whoosh", "sfx-boom"],
            "chars": [
                {"name": "BloxNews Anchor", "role": "Anchor", "voice_hint": "voice-news-anchor"},
                {"name": "Noob", "role": "Witness", "voice_hint": "voice-hero-boy"},
                {"name": "Rich CEO", "role": "Suspect", "voice_hint": "voice-villain-deep"},
            ],
        },
        "gameplay": {
            "env_seq": ["gaming_room", "obby_sky", "obby_sky", "obby_sky", "city_bank", "gaming_room"],
            "emotions": ["energetic", "energetic", "funny", "dramatic", "energetic", "funny"],
            "sfx": ["sfx-pop", "sfx-whoosh", "sfx-ding", "sfx-boom", "sfx-ding", "sfx-pop"],
            "chars": [
                {"name": "Obby Pro", "role": "Commentator", "voice_hint": "voice-commentator-fast"},
                {"name": "Noob", "role": "Challenger", "voice_hint": "voice-hero-boy"},
            ],
        },
        "dramatic": {
            "env_seq": ["brookhaven_street", "brookhaven_mansion", "city_bank", "brookhaven_street", "city_bank", "brookhaven_mansion"],
            "emotions": ["dramatic", "serious", "energetic", "dramatic", "energetic", "dramatic"],
            "sfx": ["sfx-boom", "sfx-whoosh", "sfx-ding", "sfx-boom", "sfx-ding", "sfx-boom"],
            "chars": [
                {"name": "Narrator", "role": "Narrator", "voice_hint": "voice-narrator-energetic"},
                {"name": "Noob", "role": "Underdog", "voice_hint": "voice-hero-boy"},
                {"name": "Rich CEO", "role": "Rival", "voice_hint": "voice-villain-deep"},
                {"name": "Emma", "role": "Ally", "voice_hint": "voice-girl-roleplay"},
            ],
        },
        "funny": {
            "env_seq": ["brookhaven_street", "brookhaven_mansion", "city_bank", "brookhaven_street", "gaming_room", "brookhaven_mansion"],
            "emotions": ["energetic", "funny", "dramatic", "funny", "energetic", "funny"],
            "sfx": ["sfx-pop", "sfx-ding", "sfx-boom", "sfx-whoosh", "sfx-ding", "sfx-boom"],
            "chars": [
                {"name": "Narrator", "role": "Narrator", "voice_hint": "voice-narrator-energetic"},
                {"name": "Noob", "role": "Protagonist", "voice_hint": "voice-hero-boy"},
                {"name": "Emma", "role": "Friend", "voice_hint": "voice-girl-roleplay"},
                {"name": "Rich CEO", "role": "Mayor", "voice_hint": "voice-villain-deep"},
            ],
        },
    }

    async def generate_script(
        self,
        prompt: str,
        genre: Optional[str] = None,
        format_type: Optional[str] = None,
        target_duration_sec: Optional[int] = None,
    ) -> GeneratedScriptResult:
        g, fmt, dur = detect_prompt_intent(prompt, genre, format_type, target_duration_sec)
        arch_key = g if g in self._ARCHETYPES else ("dramatic" if g in ("mystery", "action", "emotional", "cinematic") else "funny")
        arch = self._ARCHETYPES[arch_key]

        scene_count = max(5, min(14, round(dur / 10))) if dur <= 140 else max(8, min(18, round(dur / 35)))
        per_scene = round(max(4.5, dur / scene_count), 1)
        clean_topic = prompt.strip().rstrip(".")

        templates = self._build_scene_beats(clean_topic, g, fmt, scene_count, arch, per_scene)
        hook = templates[0]["dialogue"]
        twist = templates[-2]["dialogue"]

        raw = {
            "title": self._make_title(clean_topic, g, fmt),
            "genre": g,
            "format_type": fmt,
            "target_duration_sec": dur,
            "hook": hook,
            "plot_twist": twist,
            "description": f"{clean_topic}. Generated by Roblox AI Video Studio with multi-character dialogue, scene blocking, and dramatic twist.",
            "tags": ["roblox", "roblox story", g, fmt, "brookhaven", "blox"],
            "hashtags": ["#roblox", "#robloxshorts", "#brookhaven", f"#roblox{g}", "#gaming"],
            "characters": arch["chars"],
            "scenes": templates,
        }
        return _parse_json_script(raw, prompt, g, fmt, dur, self.provider_id)

    def _make_title(self, topic: str, genre: str, fmt: str) -> str:
        short = topic[:58].strip()
        prefix = {
            "horror": "DO NOT PLAY THIS: ",
            "news": "BLOXNEWS BREAKING: ",
            "gameplay": "IMPOSSIBLE CLUTCH: ",
            "dramatic": "ZERO TO BILLIONAIRE: ",
            "funny": "NOOB BROKE THE SERVER: ",
        }.get(genre, "ROBLOX STORY: ")
        return f"{prefix}{short}" if len(topic) < 48 else short

    def _build_scene_beats(
        self,
        topic: str,
        genre: str,
        fmt: str,
        count: int,
        arch: dict[str, Any],
        per_scene: float,
    ) -> list[dict[str, Any]]:
        envs = arch["env_seq"]
        emotions = arch["emotions"]
        sfx_list = arch["sfx"]
        chars = arch["chars"]
        motions = ["zoom_in", "pan_right", "zoom_out", "pan_left", "shake", "zoom_in"]
        transitions = ["fade", "wipeleft", "slideright", "fade", "zoom", "fade"]

        if genre == "horror":
            beats = [
                ("The 3 AM Warning (Hook)", chars[0]["name"], f"Stop scrolling! Never join a Brookhaven server when the player count says zero, because something is waiting inside: {topic}."),
                ("Empty Streets", chars[1]["name"], "Wait... why are all the streetlights flickering purple? Hello? Is any admin online right now?"),
                ("The Footsteps", chars[2]["name"], "You shouldn't have opened that locked basement door, Noob. Every house on this street belongs to me now."),
                ("The Discovery", chars[1]["name"], "No way! There's a hidden security room under the fountain with everyone's banned avatar trophies!"),
                ("Unexpected Twist", chars[0]["name"], "Plot twist! The Shadow Player wasn't a hacker at all—it was the server's original deleted builder trying to warn Noob!"),
                ("Escape Before Dawn", chars[1]["name"], "Hit the emergency server restart button! Subscribe right now if you survived watching until the end!"),
            ]
        elif genre == "news":
            beats = [
                ("Breaking News Alert", chars[0]["name"], f"Breaking BloxNews alert! Chaos just erupted across downtown Brookhaven: {topic}!"),
                ("Live Street Witness", chars[1]["name"], "I was just walking past the fountain with my starter scooter when the entire bank vault launched into the sky!"),
                ("The CEO Responds", chars[2]["name"], "No comment! Those gold bricks were totally legally acquired, and my lawyers are already teleporting here!"),
                ("Security Footage Reveal", chars[0]["name"], "Our studio drone just captured shocking footage showing a hidden laser tunnel right underneath the pizzeria!"),
                ("Plot Twist Investigation", chars[1]["name"], "Wait a second—check the security badge! The thief wasn't a robber, it was the CEO's own AI robot malfunctioning!"),
                ("Studio Sign-Off", chars[0]["name"], "The server is finally safe, for now. Follow BloxNews for tomorrow's emergency update!"),
            ]
        elif genre == "gameplay":
            beats = [
                ("Impossible Challenge Hook", chars[0]["name"], f"99 percent of players rage-quit on stage 42! Today we are conquering: {topic}!"),
                ("Laser Tower Warmup", chars[1]["name"], "Easy warmup! Double jump over the spinning neon bars and stick the landing on the micro-brick!"),
                ("The Troll Trap", chars[0]["name"], "Watch out! That glowing green tile is a fake floor trap—almost fell all the way back to spawn!"),
                ("Zero-HP Clutch", chars[1]["name"], "My avatar is literally hanging by one pixel! Wall-hop left, dash right—YES, WE MADE IT!"),
                ("Secret Admin Shortcut", chars[0]["name"], "Plot twist! Look behind the waterfall on stage 99—the creator hid a secret golden portal to the finish!"),
                ("Victory Crown", chars[1]["name"], "World record pace! Drop a like if you could beat this obby without checkpoints!"),
            ]
        elif genre == "dramatic":
            beats = [
                ("Zero Robux Hook", chars[0]["name"], f"Everyone laughed when Noob started with zero coins, until one secret changed everything: {topic}."),
                ("Laughed Out of the Mansion", chars[2]["name"], "Get off my marble driveway, Noob! Only billionaires are allowed inside the Golden Penthouse!"),
                ("The Hidden Vault Clue", chars[3]["name"], "Hey Noob, don't listen to him. Look behind the old arcade machine—there's a glowing keycard nobody claimed!"),
                ("The Millionaire Transformation", chars[1]["name"], "Wait... this keycard unlocked the founder's mega-tycoon! My cash counter just hit one hundred million!"),
                ("Plot Twist Takeover", chars[2]["name"], "What?! How did you just buy my entire mansion and my helicopter fleet in ten seconds?!"),
                ("The Humble Ending", chars[1]["name"], "Because kindness pays more than flexing. Now everybody's invited to the mansion party!"),
            ]
        else:  # funny / default
            beats = [
                ("Chaos Hook (3 Seconds)", chars[0]["name"], f"In three seconds, Noob is about to accidentally break the entire Brookhaven server! Here is what happened: {topic}."),
                ("The Bad Idea", chars[1]["name"], "Okay Emma, the sign says do NOT press the giant red button inside the mayor's house... so I pressed it five times."),
                ("Total Confusion", chars[2]["name"], "Noob! Why is a giant flying taco truck parked inside the mayor's swimming pool right now?!"),
                ("Mayor Confrontation", chars[3]["name"], "WHO SPAWNED FORTY BOUNCING TRAMPOLINES IN MY LIVING ROOM?! My chandeliers are orbiting the moon!"),
                ("Plot Twist", chars[0]["name"], "Plot twist! The mayor loved the chaos so much he accidentally promoted Noob to Chief Chaos Officer!"),
                ("Viral Finale", chars[1]["name"], "Best accidental promotion ever! Follow for part two before they patch this button!"),
            ]

        scenes: list[dict[str, Any]] = []
        for idx in range(count):
            b_idx = idx if idx < len(beats) - 1 else len(beats) - 1
            if idx > 0 and idx < count - 1 and idx >= len(beats) - 1:
                b_idx = 1 + ((idx - 1) % (len(beats) - 2))
            title, speaker, dialogue = beats[b_idx]
            if count > len(beats) and idx >= len(beats) - 1 and idx < count - 1:
                title = f"{title} (Part {idx})"
            env = envs[idx % len(envs)]
            emo = emotions[idx % len(emotions)]
            sfx = sfx_list[idx % len(sfx_list)]
            scenes.append(
                {
                    "title": title,
                    "visual_prompt": f"Roblox 3D blocky character {speaker} in {env.replace('_', ' ')} performing {title}: {dialogue[:100]}",
                    "camera_motion": motions[idx % len(motions)],
                    "environment": env,
                    "speaker": speaker,
                    "dialogue": dialogue,
                    "emotion": emo,
                    "sfx_hint": sfx,
                    "transition": transitions[idx % len(transitions)],
                    "duration_sec": per_scene,
                }
            )
        return scenes

    async def generate_batch_ideas(
        self,
        prompt: str,
        count: int,
        genre: Optional[str] = None,
    ) -> list[GeneratedScriptResult]:
        twists = [
            "the noob turns out to be the secret server owner",
            "a 1-coin mystery box spawns an ancient dragon",
            "the locked basement leads to an underground gold vault",
            "every player in Brookhaven swaps avatars at midnight",
            "the police officer is actually an undercover robot",
            "a glitching obby platform hides a secret admin room",
            "the abandoned pizzeria starts printing real Robux coupons",
            "a stray blocky dog reveals the mayor's hidden treasure",
            "the school bus drives straight into a neon space station",
            "a silent player wins the billionaire tycoon without moving",
        ]
        settings_pool = [
            "Brookhaven Mansion",
            "Downtown Bank Vault",
            "Midnight Subway",
            "Neon Sky Obby",
            "BloxNews Studio",
            "Abandoned School",
            "Secret Bunker",
            "Mega Yacht",
            "Pizzeria Kitchen",
            "Hospital Rooftop",
        ]
        genres_pool = [genre] if genre else ["funny", "horror", "dramatic", "mystery", "action", "news", "gameplay"]
        results: list[GeneratedScriptResult] = []
        rng = random.Random(hash(prompt) & 0xFFFFFFFF)
        for i in range(count):
            g = genres_pool[i % len(genres_pool)]
            place = settings_pool[i % len(settings_pool)]
            twist = twists[(i + rng.randint(0, 9)) % len(twists)]
            idea_prompt = f"Shorts #{i + 1}: {prompt} set in {place} where {twist}"
            res = await self.generate_script(idea_prompt, genre=g, format_type="shorts", target_duration_sec=55)
            res.title = f"#{i + 1} | {place}: {twist.title()}"
            results.append(res)
        return results

    async def transform_script(
        self,
        script_data: dict[str, Any],
        action: str,
        style_override: Optional[str] = None,
    ) -> GeneratedScriptResult:
        prompt = script_data.get("prompt") or script_data.get("title") or "Roblox story"
        genre = style_override or script_data.get("genre") or "funny"
        dur = int(script_data.get("target_duration_sec") or 60)
        if action == "expand":
            dur = min(600, max(90, int(dur * 1.6)))
        elif action == "shorten":
            dur = max(25, int(dur * 0.6))
        elif action == "regenerate":
            prompt = f"{prompt} (fresh alternate angle)"
        return await self.generate_script(prompt, genre=genre, target_duration_sec=dur)


class OllamaLLMProvider(LLMProvider):
    provider_id = "ollama"
    is_paid = False

    def __init__(self, base_url: str = "http://127.0.0.1:11434", model: str = "llama3.1") -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model

    async def _chat_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        try:
            async with httpx.AsyncClient(timeout=90.0) as client:
                resp = await client.post(
                    f"{self.base_url}/api/chat",
                    json={
                        "model": self.model,
                        "stream": False,
                        "format": "json",
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                    },
                )
        except Exception as exc:
            raise ProviderError(
                self.provider_id,
                f"Cannot reach self-hosted Ollama at {self.base_url}: {exc}",
                retryable=True,
            )
        if resp.status_code >= 400:
            raise ProviderError(
                self.provider_id,
                f"Ollama returned HTTP {resp.status_code}: {resp.text[:300]}",
                retryable=True,
            )
        content = resp.json().get("message", {}).get("content", "")
        try:
            return json.loads(content)
        except Exception as exc:
            raise ProviderError(self.provider_id, f"Ollama returned non-JSON output: {exc}")

    async def generate_script(
        self,
        prompt: str,
        genre: Optional[str] = None,
        format_type: Optional[str] = None,
        target_duration_sec: Optional[int] = None,
    ) -> GeneratedScriptResult:
        g, fmt, dur = detect_prompt_intent(prompt, genre, format_type, target_duration_sec)
        sys_p = (
            "You are a Roblox YouTube script architect. Return ONLY valid JSON with keys: "
            "title, genre, format_type, target_duration_sec, hook, plot_twist, description, "
            "tags (array), hashtags (array), characters (array of {name, role}), "
            "scenes (array of {title, visual_prompt, camera_motion, environment, speaker, dialogue, emotion, sfx_hint, transition, duration_sec}). "
            "Allowed environments: brookhaven_street, brookhaven_mansion, horror_hallway, obby_sky, news_studio, city_bank, gaming_room, forest_night."
        )
        raw = await self._chat_json(
            sys_p,
            f"Create a {dur}s {g} {fmt} Roblox video script for: {prompt}",
        )
        return _parse_json_script(raw, prompt, g, fmt, dur, self.provider_id)

    async def generate_batch_ideas(self, prompt: str, count: int, genre: Optional[str] = None) -> list[GeneratedScriptResult]:
        out = []
        for i in range(count):
            out.append(await self.generate_script(f"{prompt} (variation #{i+1})", genre=genre))
        return out

    async def transform_script(self, script_data: dict[str, Any], action: str, style_override: Optional[str] = None) -> GeneratedScriptResult:
        return await self.generate_script(
            f"{action} this script in {style_override or script_data.get('genre', 'funny')} style: {script_data.get('prompt', '')}",
            genre=style_override or script_data.get("genre"),
        )


class OpenAILLMProvider(LLMProvider):
    provider_id = "openai"
    is_paid = True

    def __init__(self, api_key: str, model: str = "gpt-4o-mini") -> None:
        self.api_key = api_key
        self.model = model

    async def _chat_json(self, system_prompt: str, user_prompt: str) -> tuple[dict[str, Any], int]:
        if not self.api_key:
            raise ProviderError(self.provider_id, "OpenAI API key is not configured.", retryable=False, requires_key=True)
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={
                    "model": self.model,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": 0.85,
                },
            )
        if resp.status_code >= 400:
            raise ProviderError(
                self.provider_id,
                f"OpenAI API error ({resp.status_code}): {resp.text[:300]}",
                retryable=resp.status_code in (429, 500, 502, 503),
            )
        data = resp.json()
        tokens = int(data.get("usage", {}).get("total_tokens", 800))
        content = data["choices"][0]["message"]["content"]
        return json.loads(content), tokens

    async def generate_script(
        self,
        prompt: str,
        genre: Optional[str] = None,
        format_type: Optional[str] = None,
        target_duration_sec: Optional[int] = None,
    ) -> GeneratedScriptResult:
        g, fmt, dur = detect_prompt_intent(prompt, genre, format_type, target_duration_sec)
        sys_p = (
            "You are an elite Roblox video producer. Output ONLY strict JSON with keys: "
            "title, genre, format_type, target_duration_sec, hook, plot_twist, description, "
            "tags (list), hashtags (list), characters (list of {name, role}), "
            "scenes (list of {title, visual_prompt, camera_motion, environment, speaker, dialogue, emotion, sfx_hint, transition, duration_sec}). "
            "Valid environments: brookhaven_street, brookhaven_mansion, horror_hallway, obby_sky, news_studio, city_bank, gaming_room, forest_night."
        )
        raw, tokens = await self._chat_json(sys_p, f"Write a {dur}s {g} ({fmt}) Roblox script: {prompt}")
        return _parse_json_script(raw, prompt, g, fmt, dur, self.provider_id, units=tokens, cost=round(tokens * 0.000001, 5))

    async def generate_batch_ideas(self, prompt: str, count: int, genre: Optional[str] = None) -> list[GeneratedScriptResult]:
        out = []
        for i in range(count):
            out.append(await self.generate_script(f"{prompt} — unique Shorts concept #{i + 1}", genre=genre, format_type="shorts", target_duration_sec=55))
        return out

    async def transform_script(self, script_data: dict[str, Any], action: str, style_override: Optional[str] = None) -> GeneratedScriptResult:
        g = style_override or script_data.get("genre") or "funny"
        dur = int(script_data.get("target_duration_sec") or 60)
        return await self.generate_script(
            f"Perform action '{action}' on this Roblox script ({script_data.get('title')}): {script_data.get('full_text', '')[:1500]}",
            genre=g,
            target_duration_sec=dur,
        )


class GeminiLLMProvider(LLMProvider):
    provider_id = "gemini"
    is_paid = True

    def __init__(self, api_key: str, model: str = "gemini-2.5-flash") -> None:
        self.api_key = api_key
        self.model = model

    async def generate_script(
        self,
        prompt: str,
        genre: Optional[str] = None,
        format_type: Optional[str] = None,
        target_duration_sec: Optional[int] = None,
    ) -> GeneratedScriptResult:
        if not self.api_key:
            raise ProviderError(self.provider_id, "Gemini API key is not configured.", retryable=False, requires_key=True)
        g, fmt, dur = detect_prompt_intent(prompt, genre, format_type, target_duration_sec)
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.api_key}"
        sys_p = (
            "Return ONLY valid JSON for a Roblox video script with keys: title, genre, format_type, "
            "target_duration_sec, hook, plot_twist, description, tags, hashtags, characters, "
            "scenes (array of {title, visual_prompt, camera_motion, environment, speaker, dialogue, emotion, sfx_hint, transition, duration_sec})."
        )
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                url,
                json={
                    "contents": [{"parts": [{"text": f"{sys_p}\n\nRequest ({dur}s, {g}, {fmt}): {prompt}"}]}],
                    "generationConfig": {"responseMimeType": "application/json"},
                },
            )
        if resp.status_code >= 400:
            raise ProviderError(self.provider_id, f"Gemini API error ({resp.status_code}): {resp.text[:300]}")
        text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        raw = json.loads(text)
        return _parse_json_script(raw, prompt, g, fmt, dur, self.provider_id, units=1.0, cost=0.001)

    async def generate_batch_ideas(self, prompt: str, count: int, genre: Optional[str] = None) -> list[GeneratedScriptResult]:
        return [
            await self.generate_script(f"{prompt} (Short idea #{i+1})", genre=genre, format_type="shorts", target_duration_sec=55)
            for i in range(count)
        ]

    async def transform_script(self, script_data: dict[str, Any], action: str, style_override: Optional[str] = None) -> GeneratedScriptResult:
        return await self.generate_script(
            f"{action} this script: {script_data.get('full_text', '')[:1500]}",
            genre=style_override or script_data.get("genre"),
            target_duration_sec=script_data.get("target_duration_sec"),
        )
