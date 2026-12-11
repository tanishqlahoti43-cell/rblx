from __future__ import annotations

import base64
import math
import random
from pathlib import Path
from typing import Any

import httpx
from PIL import Image, ImageDraw, ImageFont

from app.providers.base import ProviderError, VisualAssetResult, VisualProvider


ASPECT_DIMS = {
    "9:16": (720, 1280),
    "16:9": (1280, 720),
    "1:1": (720, 720),
}


def _load_font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = (
        ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"]
        if bold
        else ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"]
    )
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _hex_rgb(hex_color: str, fallback: tuple[int, int, int] = (59, 130, 246)) -> tuple[int, int, int]:
    s = hex_color.strip().lstrip("#")
    if len(s) == 6:
        try:
            return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
        except ValueError:
            pass
    return fallback


def _shade(rgb: tuple[int, int, int], factor: float) -> tuple[int, int, int]:
    return (
        max(0, min(255, int(rgb[0] * factor))),
        max(0, min(255, int(rgb[1] * factor))),
        max(0, min(255, int(rgb[2] * factor))),
    )


def _draw_block_3d(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    w: int,
    h: int,
    color: tuple[int, int, int],
    depth: int = 12,
    outline: tuple[int, int, int] = (15, 23, 42),
) -> None:
    top = _shade(color, 1.18)
    side = _shade(color, 0.72)
    draw.polygon(
        [(x, y), (x + depth, y - depth // 2), (x + w + depth, y - depth // 2), (x + w, y)],
        fill=top,
        outline=outline,
    )
    draw.polygon(
        [(x + w, y), (x + w + depth, y - depth // 2), (x + w + depth, y + h - depth // 2), (x + w, y + h)],
        fill=side,
        outline=outline,
    )
    draw.rectangle([x, y, x + w, y + h], fill=color, outline=outline, width=2)


def _draw_gradient(img: Image.Image, top_rgb: tuple[int, int, int], bot_rgb: tuple[int, int, int]) -> None:
    w, h = img.size
    draw = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(1, h - 1)
        r = int(top_rgb[0] * (1 - t) + bot_rgb[0] * t)
        g = int(top_rgb[1] * (1 - t) + bot_rgb[1] * t)
        b = int(top_rgb[2] * (1 - t) + bot_rgb[2] * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b))


def _draw_roblox_avatar(
    draw: ImageDraw.ImageDraw,
    cx: int,
    ground_y: int,
    scale: float,
    appearance: dict[str, Any],
    emotion: str,
    name: str,
    is_speaking: bool = True,
) -> None:
    skin = _hex_rgb(str(appearance.get("skin", "#F7D348")), (247, 211, 72))
    shirt = _hex_rgb(str(appearance.get("shirt", "#2563EB")), (37, 99, 235))
    pants = _hex_rgb(str(appearance.get("pants", "#22C55E")), (34, 197, 94))
    acc = str(appearance.get("accessory", ""))

    leg_w = int(34 * scale)
    leg_h = int(78 * scale)
    torso_w = int(78 * scale)
    torso_h = int(86 * scale)
    arm_w = int(30 * scale)
    arm_h = int(78 * scale)
    head_w = int(58 * scale)
    head_h = int(56 * scale)
    depth = max(8, int(14 * scale))

    # Drop shadow
    draw.ellipse(
        [cx - int(58 * scale), ground_y - int(12 * scale), cx + int(66 * scale), ground_y + int(16 * scale)],
        fill=(10, 14, 24),
    )

    # Legs
    _draw_block_3d(draw, cx - leg_w - int(4 * scale), ground_y - leg_h, leg_w, leg_h, pants, depth)
    _draw_block_3d(draw, cx + int(4 * scale), ground_y - leg_h, leg_w, leg_h, pants, depth)

    # Torso
    ty = ground_y - leg_h - torso_h
    tx = cx - torso_w // 2
    _draw_block_3d(draw, tx, ty, torso_w, torso_h, shirt, depth)

    # Arms (raised slightly if energetic/scary/speaking)
    arm_lift = int(-18 * scale) if (is_speaking and emotion in ("energetic", "funny", "scary")) else 0
    _draw_block_3d(draw, tx - arm_w - int(4 * scale), ty + arm_lift, arm_w, arm_h, skin, depth // 2)
    _draw_block_3d(draw, tx + torso_w + int(4 * scale), ty, arm_w, arm_h, skin, depth // 2)

    # Head
    hy = ty - head_h - int(6 * scale)
    hx = cx - head_w // 2
    _draw_block_3d(draw, hx, hy, head_w, head_h, skin, depth)

    # Face expressions
    eye_y = hy + int(head_h * 0.38)
    eye_l = hx + int(head_w * 0.30)
    eye_r = hx + int(head_w * 0.70)
    eye_r_sz = max(3, int(5 * scale))
    if emotion == "scary" or acc == "glow_eyes":
        draw.ellipse([eye_l - eye_r_sz - 2, eye_y - eye_r_sz - 2, eye_l + eye_r_sz + 2, eye_y + eye_r_sz + 2], fill=(239, 68, 68))
        draw.ellipse([eye_r - eye_r_sz - 2, eye_y - eye_r_sz - 2, eye_r + eye_r_sz + 2, eye_y + eye_r_sz + 2], fill=(239, 68, 68))
    else:
        draw.ellipse([eye_l - eye_r_sz, eye_y - eye_r_sz, eye_l + eye_r_sz, eye_y + eye_r_sz], fill=(15, 23, 42))
        draw.ellipse([eye_r - eye_r_sz, eye_y - eye_r_sz, eye_r + eye_r_sz, eye_y + eye_r_sz], fill=(15, 23, 42))

    mouth_y = hy + int(head_h * 0.68)
    if emotion in ("surprised", "scary"):
        draw.ellipse([cx - int(9 * scale), mouth_y - int(7 * scale), cx + int(9 * scale), mouth_y + int(10 * scale)], fill=(15, 23, 42))
    elif emotion in ("happy", "funny", "energetic"):
        draw.arc([cx - int(14 * scale), mouth_y - int(10 * scale), cx + int(14 * scale), mouth_y + int(10 * scale)], 15, 165, fill=(15, 23, 42), width=max(2, int(3 * scale)))
    else:
        draw.line([(cx - int(10 * scale), mouth_y), (cx + int(10 * scale), mouth_y)], fill=(15, 23, 42), width=max(2, int(3 * scale)))

    # Accessories
    if acc == "crown":
        pts = [
            (hx + 6, hy - 2),
            (hx + 10, hy - int(20 * scale)),
            (cx - 8, hy - int(8 * scale)),
            (cx, hy - int(24 * scale)),
            (cx + 8, hy - int(8 * scale)),
            (hx + head_w - 10, hy - int(20 * scale)),
            (hx + head_w - 6, hy - 2),
        ]
        draw.polygon(pts, fill=(250, 204, 21), outline=(161, 98, 7))
    elif acc == "cap":
        _draw_block_3d(draw, hx - 4, hy - int(14 * scale), head_w + 8, int(14 * scale), (220, 38, 38), 8)
        draw.rectangle([hx + head_w // 2, hy - int(6 * scale), hx + head_w + int(18 * scale), hy + 2], fill=(185, 28, 28))
    elif acc == "headphones":
        draw.arc([hx - 6, hy - 14, hx + head_w + 6, hy + 24], 180, 360, fill=(139, 92, 246), width=max(4, int(6 * scale)))
        draw.rectangle([hx - 10, eye_y - 10, hx + 2, eye_y + 14], fill=(139, 92, 246))
        draw.rectangle([hx + head_w - 2, eye_y - 10, hx + head_w + 10, eye_y + 14], fill=(139, 92, 246))

    # Speaker name tag
    font = _load_font(max(14, int(18 * scale)), bold=True)
    bbox = draw.textbbox((0, 0), name, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    tag_x1 = cx - tw // 2 - 12
    tag_y1 = hy - int(44 * scale)
    tag_bg = (139, 92, 246) if is_speaking else (30, 41, 59)
    draw.rounded_rectangle([tag_x1, tag_y1, tag_x1 + tw + 24, tag_y1 + th + 12], radius=10, fill=tag_bg, outline=(255, 255, 255), width=2)
    draw.text((tag_x1 + 12, tag_y1 + 5), name, fill=(255, 255, 255), font=font)


class LocalRoblox25DRenderer(VisualProvider):
    """Real procedural 2.5D Roblox-style scene & character compositor built with Pillow."""

    provider_id = "local_roblox_25d"
    is_paid = False

    _CHAR_DEFAULTS = {
        "Noob": {"skin": "#F7D348", "shirt": "#2563EB", "pants": "#22C55E", "accessory": "cap"},
        "Rich CEO": {"skin": "#F3C6A5", "shirt": "#1E1B4B", "pants": "#0F172A", "accessory": "crown"},
        "Emma": {"skin": "#F5CBA7", "shirt": "#A855F7", "pants": "#3B82F6", "accessory": "headphones"},
        "Shadow Player": {"skin": "#334155", "shirt": "#09090B", "pants": "#020617", "accessory": "glow_eyes"},
        "BloxNews Anchor": {"skin": "#E8B49A", "shirt": "#DC2626", "pants": "#1E293B", "accessory": "mic"},
        "Obby Pro": {"skin": "#F6C9A5", "shirt": "#06B6D4", "pants": "#1D4ED8", "accessory": "headphones"},
        "Narrator": {"skin": "#F7D348", "shirt": "#6D28D9", "pants": "#1E293B", "accessory": "headphones"},
    }

    async def generate_scene_visual(
        self,
        scene: dict[str, Any],
        output_dir: Path,
        aspect_ratio: str,
        style: str,
        characters: list[dict[str, Any]] | None = None,
    ) -> VisualAssetResult:
        w, h = ASPECT_DIMS.get(aspect_ratio, (720, 1280))
        env = str(scene.get("environment") or "brookhaven_street")
        speaker = str(scene.get("speaker") or "Narrator")
        emotion = str(scene.get("emotion") or "energetic")
        title = str(scene.get("title") or "Roblox Scene")

        img = Image.new("RGB", (w, h), (15, 23, 42))
        draw = ImageDraw.Draw(img)

        self._paint_environment(img, draw, env, w, h)

        scale = min(w, h) / 720.0 * 1.15
        ground_y = int(h * 0.78)

        # Resolve main speaker appearance
        app = dict(self._CHAR_DEFAULTS.get(speaker, {"skin": "#F7D348", "shirt": "#3B82F6", "pants": "#1E293B"}))
        if characters:
            for c in characters:
                if str(c.get("name", "")).lower() == speaker.lower() and isinstance(c.get("appearance_json"), dict):
                    app.update(c["appearance_json"])

        # Draw companion character in background for roleplay depth
        companion_name = "Emma" if speaker != "Emma" else "Noob"
        comp_app = self._CHAR_DEFAULTS[companion_name]
        _draw_roblox_avatar(
            draw,
            int(w * 0.25),
            ground_y - int(18 * scale),
            scale * 0.85,
            comp_app,
            "happy" if env != "horror_hallway" else "surprised",
            companion_name,
            is_speaking=False,
        )

        # Draw active speaker prominently
        _draw_roblox_avatar(
            draw,
            int(w * 0.62),
            ground_y,
            scale * 1.05,
            app,
            emotion,
            speaker,
            is_speaking=True,
        )

        # Top scene badge
        badge_font = _load_font(max(18, int(24 * (w / 720.0))), bold=True)
        badge_text = f"  {title.upper()}  "
        bb = draw.textbbox((0, 0), badge_text, font=badge_font)
        bw = bb[2] - bb[0]
        bh = bb[3] - bb[1]
        draw.rounded_rectangle(
            [28, 34, min(w - 28, 28 + bw + 24), 34 + bh + 18],
            radius=14,
            fill=(15, 23, 42),
            outline=(139, 92, 246),
            width=3,
        )
        draw.text((40, 42), badge_text, fill=(248, 250, 252), font=badge_font)

        if env == "news_studio":
            # Breaking news lower-third banner
            bar_y = int(h * 0.84)
            draw.rectangle([0, bar_y, w, bar_y + int(72 * (h / 1280.0 + 0.5))], fill=(185, 28, 28))
            nfont = _load_font(max(20, int(26 * (w / 720.0))), bold=True)
            draw.text((32, bar_y + 16), "BLOXNEWS LIVE  |  BREAKING SERVER REPORT", fill=(255, 255, 255), font=nfont)

        output_dir.mkdir(parents=True, exist_ok=True)
        out_path = output_dir / f"scene_{scene.get('id', random.randint(1000,9999))}.png"
        img.save(out_path, format="PNG")
        return VisualAssetResult(
            file_path=out_path,
            is_video=False,
            width=w,
            height=h,
            provider_used=self.provider_id,
            units_used=1.0,
            estimated_cost_usd=0.0,
        )

    def _paint_environment(self, img: Image.Image, draw: ImageDraw.ImageDraw, env: str, w: int, h: int) -> None:
        horizon = int(h * 0.62)
        if env in ("horror_hallway", "forest_night"):
            _draw_gradient(img, (10, 8, 26), (30, 16, 48))
            # Moon & eerie glow
            draw.ellipse([int(w * 0.72), int(h * 0.08), int(w * 0.72) + 95, int(h * 0.08) + 95], fill=(226, 232, 240))
            draw.rectangle([0, horizon, w, h], fill=(17, 24, 39))
            if env == "horror_hallway":
                # Corridor perspective lines & flickering red doorway
                _draw_block_3d(draw, int(w * 0.05), int(h * 0.18), int(w * 0.16), int(h * 0.55), (30, 27, 75), 18)
                _draw_block_3d(draw, int(w * 0.78), int(h * 0.18), int(w * 0.16), int(h * 0.55), (30, 27, 75), 18)
                _draw_block_3d(draw, int(w * 0.42), int(h * 0.25), int(w * 0.16), int(h * 0.37), (127, 29, 29), 12)
            else:
                for px in (0.08, 0.22, 0.78, 0.90):
                    tx = int(w * px)
                    _draw_block_3d(draw, tx, horizon - 120, 26, 120, (69, 39, 25), 8)
                    _draw_block_3d(draw, tx - 38, horizon - 210, 100, 100, (20, 83, 45), 14)
        elif env == "obby_sky":
            _draw_gradient(img, (14, 165, 233), (124, 58, 237))
            # Floating neon blocks
            colors = [(239, 68, 68), (245, 158, 11), (34, 197, 94), (6, 182, 212), (168, 85, 247)]
            for idx, col in enumerate(colors):
                bx = int(w * (0.08 + idx * 0.18))
                by = int(h * (0.64 - (idx % 3) * 0.08))
                _draw_block_3d(draw, bx, by, int(w * 0.14), 34, col, 14)
            draw.rectangle([0, int(h * 0.78), w, h], fill=(30, 41, 59))
        elif env == "news_studio":
            _draw_gradient(img, (15, 23, 42), (30, 58, 138))
            draw.rectangle([0, horizon, w, h], fill=(15, 23, 42))
            _draw_block_3d(draw, int(w * 0.12), int(h * 0.18), int(w * 0.76), int(h * 0.32), (30, 64, 175), 16)
            _draw_block_3d(draw, int(w * 0.18), int(h * 0.65), int(w * 0.64), int(h * 0.13), (220, 38, 38), 18)
        elif env == "city_bank":
            _draw_gradient(img, (15, 23, 42), (51, 65, 85))
            draw.rectangle([0, horizon, w, h], fill=(71, 85, 105))
            _draw_block_3d(draw, int(w * 0.30), int(h * 0.22), int(w * 0.40), int(h * 0.40), (148, 163, 184), 22)
            draw.ellipse([int(w * 0.40), int(h * 0.28), int(w * 0.60), int(h * 0.56)], fill=(100, 116, 139), outline=(250, 204, 21), width=6)
            # Gold bricks
            for gx in (0.14, 0.74):
                _draw_block_3d(draw, int(w * gx), horizon - 38, 86, 38, (234, 179, 8), 12)
        elif env == "gaming_room":
            _draw_gradient(img, (17, 24, 39), (88, 28, 135))
            draw.rectangle([0, horizon, w, h], fill=(15, 23, 42))
            _draw_block_3d(draw, int(w * 0.18), int(h * 0.26), int(w * 0.28), int(h * 0.22), (6, 182, 212), 14)
            _draw_block_3d(draw, int(w * 0.52), int(h * 0.26), int(w * 0.28), int(h * 0.22), (168, 85, 247), 14)
        elif env == "brookhaven_mansion":
            _draw_gradient(img, (56, 189, 248), (192, 132, 252))
            draw.rectangle([0, horizon, w, h], fill=(226, 232, 240))
            _draw_block_3d(draw, int(w * 0.14), int(h * 0.18), int(w * 0.72), int(h * 0.44), (248, 250, 252), 20)
            _draw_block_3d(draw, int(w * 0.38), int(h * 0.34), int(w * 0.24), int(h * 0.28), (250, 204, 21), 12)
        else:  # brookhaven_street
            _draw_gradient(img, (56, 189, 248), (186, 230, 253))
            draw.ellipse([int(w * 0.76), int(h * 0.08), int(w * 0.76) + 84, int(h * 0.08) + 84], fill=(253, 224, 71))
            # Grass & road
            draw.rectangle([0, horizon, w, int(h * 0.72)], fill=(34, 197, 94))
            draw.rectangle([0, int(h * 0.72), w, h], fill=(51, 65, 85))
            for sx in range(20, w, 120):
                draw.rectangle([sx, int(h * 0.84), sx + 64, int(h * 0.86)], fill=(250, 204, 21))
            # Blocky Brookhaven houses
            _draw_block_3d(draw, int(w * 0.06), horizon - 170, int(w * 0.28), 170, (248, 113, 113), 18)
            _draw_block_3d(draw, int(w * 0.64), horizon - 200, int(w * 0.30), 200, (96, 165, 250), 18)
            # Blocky car
            _draw_block_3d(draw, int(w * 0.36), int(h * 0.68), 130, 44, (139, 92, 246), 14)


class OpenAIImageProvider(VisualProvider):
    provider_id = "openai_image"
    is_paid = True

    def __init__(self, api_key: str, model: str = "gpt-image-1") -> None:
        self.api_key = api_key
        self.model = model

    async def generate_scene_visual(
        self,
        scene: dict[str, Any],
        output_dir: Path,
        aspect_ratio: str,
        style: str,
        characters: list[dict[str, Any]] | None = None,
    ) -> VisualAssetResult:
        if not self.api_key:
            raise ProviderError(self.provider_id, "OpenAI API key is not configured.", retryable=False, requires_key=True)
        size = "1024x1536" if aspect_ratio == "9:16" else ("1536x1024" if aspect_ratio == "16:9" else "1024x1024")
        prompt = f"Stylized 3D blocky voxel-inspired game animation scene ({style}): {scene.get('visual_prompt')}. Vibrant cinematic lighting, no text overlays."
        async with httpx.AsyncClient(timeout=90.0) as client:
            resp = await client.post(
                "https://api.openai.com/v1/images/generations",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={"model": self.model, "prompt": prompt, "size": size, "n": 1},
            )
        if resp.status_code >= 400:
            raise ProviderError(self.provider_id, f"OpenAI Image API error ({resp.status_code}): {resp.text[:300]}")
        item = resp.json()["data"][0]
        output_dir.mkdir(parents=True, exist_ok=True)
        out_path = output_dir / f"scene_{scene.get('id', 'img')}.png"
        if item.get("b64_json"):
            out_path.write_bytes(base64.b64decode(item["b64_json"]))
        elif item.get("url"):
            async with httpx.AsyncClient(timeout=60.0) as client:
                dl = await client.get(item["url"])
                out_path.write_bytes(dl.content)
        else:
            raise ProviderError(self.provider_id, "OpenAI Image API returned neither b64_json nor url.")
        w, h = ASPECT_DIMS.get(aspect_ratio, (720, 1280))
        return VisualAssetResult(file_path=out_path, is_video=False, width=w, height=h, provider_used=self.provider_id, units_used=1.0, estimated_cost_usd=0.04)


class GeminiImagenProvider(VisualProvider):
    provider_id = "gemini_imagen"
    is_paid = True

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    async def generate_scene_visual(
        self,
        scene: dict[str, Any],
        output_dir: Path,
        aspect_ratio: str,
        style: str,
        characters: list[dict[str, Any]] | None = None,
    ) -> VisualAssetResult:
        if not self.api_key:
            raise ProviderError(self.provider_id, "Gemini API key is not configured.", retryable=False, requires_key=True)
        url = f"https://generativelanguage.googleapis.com/v1beta/models/imagen-3.0-generate-002:predict?key={self.api_key}"
        async with httpx.AsyncClient(timeout=90.0) as client:
            resp = await client.post(
                url,
                json={
                    "instances": [{"prompt": f"3D blocky voxel game animation scene: {scene.get('visual_prompt')}"}],
                    "parameters": {"sampleCount": 1, "aspectRatio": aspect_ratio},
                },
            )
        if resp.status_code >= 400:
            raise ProviderError(self.provider_id, f"Gemini Imagen error ({resp.status_code}): {resp.text[:300]}")
        b64 = resp.json()["predictions"][0]["bytesBase64Encoded"]
        output_dir.mkdir(parents=True, exist_ok=True)
        out_path = output_dir / f"scene_{scene.get('id', 'img')}.png"
        out_path.write_bytes(base64.b64decode(b64))
        w, h = ASPECT_DIMS.get(aspect_ratio, (720, 1280))
        return VisualAssetResult(file_path=out_path, is_video=False, width=w, height=h, provider_used=self.provider_id, units_used=1.0, estimated_cost_usd=0.03)


class FalVideoProvider(VisualProvider):
    provider_id = "fal_video"
    is_paid = True

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    async def generate_scene_visual(
        self,
        scene: dict[str, Any],
        output_dir: Path,
        aspect_ratio: str,
        style: str,
        characters: list[dict[str, Any]] | None = None,
    ) -> VisualAssetResult:
        if not self.api_key:
            raise ProviderError(self.provider_id, "Fal.ai API key is not configured.", retryable=False, requires_key=True)
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                "https://fal.run/fal-ai/flux/schnell",
                headers={"Authorization": f"Key {self.api_key}"},
                json={"prompt": f"3D blocky Roblox-style animated world, {scene.get('visual_prompt')}", "num_images": 1},
            )
        if resp.status_code >= 400:
            raise ProviderError(self.provider_id, f"Fal.ai error ({resp.status_code}): {resp.text[:300]}")
        img_url = resp.json()["images"][0]["url"]
        output_dir.mkdir(parents=True, exist_ok=True)
        out_path = output_dir / f"scene_{scene.get('id', 'fal')}.png"
        async with httpx.AsyncClient(timeout=60.0) as client:
            dl = await client.get(img_url)
            out_path.write_bytes(dl.content)
        w, h = ASPECT_DIMS.get(aspect_ratio, (720, 1280))
        return VisualAssetResult(file_path=out_path, is_video=False, width=w, height=h, provider_used=self.provider_id, units_used=1.0, estimated_cost_usd=0.015)


class ReplicateProvider(VisualProvider):
    provider_id = "replicate"
    is_paid = True

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    async def generate_scene_visual(
        self,
        scene: dict[str, Any],
        output_dir: Path,
        aspect_ratio: str,
        style: str,
        characters: list[dict[str, Any]] | None = None,
    ) -> VisualAssetResult:
        if not self.api_key:
            raise ProviderError(self.provider_id, "Replicate API token is not configured.", retryable=False, requires_key=True)
        raise ProviderError(
            self.provider_id,
            "Replicate prediction requires a model version deployment; verify token & model endpoint in AI Models.",
            retryable=False,
        )
