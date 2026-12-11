from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.routers import (
    agent,
    auth,
    editor,
    library,
    models_router,
    projects,
    scripts,
    settings_router,
    voices,
)
from app.security import decode_access_token, rate_limiter
from app.seed import seed_defaults
from app.services.job_worker import job_worker
from app.ws_manager import ws_manager

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_defaults(db)
    finally:
        db.close()

    await job_worker.start()
    try:
        yield
    finally:
        await job_worker.stop()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

origins = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    if request.url.path.startswith("/api/"):
        client_ip = request.client.host if request.client else "unknown"
        rate_limiter.check(client_ip)
    return await call_next(request)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "database_backend": "postgresql" if "postgresql" in settings.DATABASE_URL else "sqlite",
    }


@app.websocket("/ws/events")
async def websocket_events(websocket: WebSocket, token: str):
    try:
        payload = decode_access_token(token)
        user_id = payload.get("sub")
        if not user_id:
            await websocket.close(code=4401)
            return
    except Exception:
        await websocket.close(code=4401)
        return

    await ws_manager.connect(user_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        await ws_manager.disconnect(user_id, websocket)
    except Exception:
        await ws_manager.disconnect(user_id, websocket)


app.include_router(auth.router)
app.include_router(projects.router)
app.include_router(scripts.router)
app.include_router(editor.router)
app.include_router(voices.router)
app.include_router(library.router)
app.include_router(agent.router)
app.include_router(models_router.router)
app.include_router(settings_router.router)
