# Roblox AI Video Studio

A full-stack, autonomous AI-powered Roblox video creation studio built with **Next.js (TypeScript, Tailwind CSS, Framer Motion)**, **FastAPI (Python)**, **SQLAlchemy (SQLite / PostgreSQL)**, and **FFmpeg**.

## Implemented Architecture

### Backend (`backend/app/`)
- **Core & Database**: `config.py`, `database.py` (SQLite default at `backend/data/roblox_studio.db`, PostgreSQL ready via `DATABASE_URL`), `models.py` (13 relational tables with per-user isolation).
- **Security**: `security.py` (bcrypt password hashing, JWT authentication, Fernet AES-128 + HMAC API key encryption at rest, per-IP rate limiting). API keys are never exposed in plaintext to the frontend.
- **Modular Provider Layer (`backend/app/providers/`)**:
  - **LLM**: `LocalStoryEngine` (zero-key local Roblox story architect), `OllamaLLMProvider` (self-hosted local models), `OpenAILLMProvider`, `GeminiLLMProvider`.
  - **Visuals**: `LocalRoblox25DRenderer` (procedural 2.5D blocky avatars & Brookhaven/Horror/Obby/News/Bank/Gaming environments rendered via Pillow), `OpenAIImageProvider`, `GeminiImagenProvider`, `FalVideoProvider`, `ReplicateProvider`.
  - **Voice / TTS**: `EdgeTTSProvider` (Microsoft Edge Neural voices), `LocalSAPITTSProvider` (100% offline Windows Speech Synthesis), `OpenAITTSProvider`, `ElevenLabsTTSProvider`.
- **Production Services (`backend/app/services/`)**:
  - `script_engine.py`: Prompt intent parser, single & batch (up to 100) script generation, regenerate/expand/shorten/rewrite transforms.
  - `video_engine.py`: 10-step production pipeline (script -> scene plan -> visuals -> voiceovers -> audio duration sync -> Pillow-rendered captions & SRT -> FFmpeg camera motion, transitions, SFX, and ducked BGM -> MP4 export in `9:16`, `16:9`, and `1:1`).
  - `job_worker.py`: Persistent DB-backed async queue with configurable concurrency, exponential backoff retries, crash recovery on restart, and autonomous background script generation.
  - `agent_service.py`: Autonomous AI Agent supporting single & multi-topic batch production with an explicit permission gate before invoking paid external providers.
- **Built-in Royalty-Free Audio**: `seed.py` synthesizes procedural WAV background music (`bgm-*`) and sound effects (`sfx-*`) on first startup.

### Frontend (`frontend/src/`)
10-section dark glassmorphism SaaS dashboard (`page.tsx` & `components/`):
1. **Home** — Hero prompt box with **"Generate My Video"** CTA, 6-stage WebSocket live pipeline tracker, templates, recent videos.
2. **Create Video** — Studio builder for genre, style, aspect ratio, duration, providers, BGM, and captions.
3. **AI Script Generator** — Single & 100-idea batch generator, autonomous background toggle, interactive script editor & transforms.
4. **Autonomous Agent** — Single & batch topic queue runner, live execution trace, background job queue, paid-service approval cards.
5. **Video Editor** — Drag-and-drop scene timeline, trim/extend, voice speed/volume, SFX, BGM mixing, single-scene regeneration, scene/full preview, and `9:16` / `16:9` / `1:1` export.
6. **My Projects** — Status filters, retry failed jobs, delete, download MP4.
7. **Script Library** — Saved scripts, reusable character presets, custom audio uploads & BGM/SFX player, templates.
8. **Voice Library** — Multi-character voice presets with live audio audition.
9. **AI Models** — Provider health checks, quota disclosures, usage & cost accounting.
10. **Settings** — Encrypted API key manager, concurrency/retry controls, storage stats & cleanup.

## Running Locally

### 1. Backend
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 2. Frontend
```powershell
cd frontend
npm.cmd run dev
```
Or run `.\start_studio.ps1` from the project root and open `http://localhost:3000`.

## Credentials & External Providers (Optional)
Out of the box, the studio works with **zero paid API keys** using `LocalStoryEngine`, `LocalRoblox25DRenderer`, `EdgeTTSProvider`, `LocalSAPITTSProvider`, and `imageio-ffmpeg`.

To enable cloud AI providers, add your keys in **Settings -> Encrypted Provider Credentials** (or in `.env`):
- `OPENAI_API_KEY` — OpenAI GPT-4o Mini, `gpt-image-1`, and `tts-1`
- `GEMINI_API_KEY` — Google Gemini 2.5 Flash & Imagen 3
- `ELEVENLABS_API_KEY` — ElevenLabs character voices
- `FAL_API_KEY` — Fal.ai image/video generation
- `REPLICATE_API_TOKEN` — Replicate predictions
- `OLLAMA_BASE_URL` — Self-hosted Ollama (default `http://127.0.0.1:11434`)

## Testing
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest tests\test_pipeline.py -v
```
