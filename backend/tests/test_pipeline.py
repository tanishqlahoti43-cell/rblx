from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi.testclient import TestClient

from app.database import Base, SessionLocal, engine
from app.main import app
from app.seed import seed_defaults


def test_full_studio_end_to_end():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_defaults(db)
    finally:
        db.close()

    with TestClient(app) as client:
        # 1. Health check
        r = client.get("/api/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

        # 2. Register & Auth
        r = client.post("/api/auth/demo")
        assert r.status_code == 200
        token = r.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 3. Encrypted API Key upsert + verify never returned in plaintext
        r = client.post(
            "/api/settings/api-keys",
            headers=headers,
            json={"provider": "openai", "api_key": "sk-test-secret-99998888", "is_enabled": False},
        )
        assert r.status_code == 200
        assert "99998888" not in r.json()["key_hint"] or "..." in r.json()["key_hint"]
        assert "sk-test-secret-99998888" not in str(r.json())

        # 4. Batch 100 Roblox Shorts Ideas & Scripts
        r = client.post(
            "/api/scripts/generate",
            headers=headers,
            json={
                "prompt": "Viral Roblox Brookhaven and Obby twists",
                "batch_count": 100,
                "save_to_library": True,
            },
        )
        assert r.status_code == 200
        assert r.json()["count"] == 100
        first_script_id = r.json()["scripts"][0]["id"]

        # 5. Transform script (expand)
        r = client.post(
            f"/api/scripts/{first_script_id}/transform",
            headers=headers,
            json={"action": "expand", "style_override": "horror"},
        )
        assert r.status_code == 200
        assert r.json()["genre"] == "horror"

        # 6. Voice test (offline SAPI guaranteed)
        r = client.post(
            "/api/voices/test",
            headers=headers,
            json={
                "voice_preset_id": "voice-local-offline-zira",
                "text": "Testing Roblox studio narration voice.",
                "speed": 1.0,
            },
        )
        assert r.status_code == 200
        assert r.json()["duration_sec"] > 0.5

        # 7. Paid service permission gate test
        r = client.post(
            "/api/agent/runs",
            headers=headers,
            json={
                "instruction": "Create a horror video using OpenAI",
                "mode": "single",
                "llm_provider": "openai",
                "paid_approved": False,
            },
        )
        assert r.status_code == 200
        assert r.json()["status"] == "awaiting_approval"
        assert r.json()["requires_paid_approval"] is True

        # 8. Real full video generation using Local Story Engine + Local 2.5D + Local SAPI/Edge TTS + FFmpeg
        r = client.post(
            "/api/projects",
            headers=headers,
            json={
                "prompt": "Make a 30-second Roblox Brookhaven funny story about Noob buying a flying taco truck",
                "title": "Flying Taco Truck Test",
                "aspect_ratio": "9:16",
                "target_duration_sec": 25,
                "llm_provider": "local_story_engine",
                "visual_provider": "local_roblox_25d",
                "tts_provider": "local_sapi",
            },
        )
        assert r.status_code == 201 or r.status_code == 200
        project_id = r.json()["id"]

        # Wait for worker to finish rendering real MP4
        import time
        final_proj = None
        for _ in range(90):
            pr = client.get(f"/api/projects/{project_id}", headers=headers)
            assert pr.status_code == 200
            final_proj = pr.json()
            if final_proj["status"] in ("completed", "failed"):
                break
            time.sleep(1.0)

        assert final_proj is not None
        assert final_proj["status"] == "completed", f"Pipeline failed: {final_proj.get('error_message')}"
        assert final_proj["duration_sec"] > 5.0
        assert len(final_proj["scenes"]) >= 5

        # 9. Verify real MP4 video & SRT download
        vr = client.get(f"/api/projects/{project_id}/video", headers=headers)
        assert vr.status_code == 200
        assert len(vr.content) > 50000

        sr = client.get(f"/api/projects/{project_id}/srt", headers=headers)
        assert sr.status_code == 200
        assert "-->" in sr.text

        # 10. Verify Video Editor single-scene regeneration & 16:9 export
        scene0_id = final_proj["scenes"][0]["id"]
        rr = client.post(f"/api/editor/scenes/{scene0_id}/regenerate?visual=true&audio=false", headers=headers)
        assert rr.status_code == 200

        er = client.post(
            f"/api/editor/projects/{project_id}/export",
            headers=headers,
            json={"aspect_ratio": "16:9"},
        )
        assert er.status_code == 200
        dl = client.get(er.json()["download_url"], headers=headers)
        assert dl.status_code == 200
        assert len(dl.content) > 50000
