from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.models import Job, Project, UserSettings
from app.providers.base import ProviderError
from app.services.script_engine import generate_scripts_service
from app.services.video_engine import run_full_video_pipeline
from app.ws_manager import ws_manager

logger = logging.getLogger("roblox_studio.worker")


class JobWorkerManager:
    def __init__(self) -> None:
        self._running = False
        self._dispatcher_task: Optional[asyncio.Task] = None
        self._autonomous_task: Optional[asyncio.Task] = None
        self._active_tasks: set[asyncio.Task] = set()
        self._semaphore = asyncio.Semaphore(settings.MAX_CONCURRENCY)
        self._last_auto_run: dict[str, float] = {}

    async def start(self) -> None:
        if self._running:
            return
        self._running = True
        # Crash recovery: reset interrupted running jobs back to queued
        db = SessionLocal()
        try:
            interrupted = db.query(Job).filter(Job.status == "running").all()
            for j in interrupted:
                j.status = "queued"
                j.error_message = "Recovered after server restart; re-queued."
            interrupted_projects = db.query(Project).filter(Project.status == "running").all()
            for p in interrupted_projects:
                p.status = "queued"
                p.current_stage = "queued"
            db.commit()
        finally:
            db.close()

        self._dispatcher_task = asyncio.create_task(self._dispatch_loop())
        self._autonomous_task = asyncio.create_task(self._autonomous_script_loop())
        logger.info("JobWorkerManager started (max_concurrency=%s)", settings.MAX_CONCURRENCY)

    async def stop(self) -> None:
        self._running = False
        for t in (self._dispatcher_task, self._autonomous_task):
            if t:
                t.cancel()
        for t in list(self._active_tasks):
            t.cancel()

    async def _dispatch_loop(self) -> None:
        while self._running:
            try:
                await asyncio.sleep(0.8)
                if self._semaphore._value <= 0:
                    continue
                db = SessionLocal()
                try:
                    job = (
                        db.query(Job)
                        .filter(Job.status == "queued")
                        .order_by(Job.priority.asc(), Job.created_at.asc())
                        .first()
                    )
                    if not job:
                        continue
                    job.status = "running"
                    job.started_at = datetime.now(timezone.utc)
                    job.attempts = (job.attempts or 0) + 1
                    db.commit()
                    job_id = job.id
                finally:
                    db.close()

                task = asyncio.create_task(self._execute_job_with_semaphore(job_id))
                self._active_tasks.add(task)
                task.add_done_callback(self._active_tasks.discard)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.exception("Dispatcher loop error: %s", exc)
                await asyncio.sleep(2.0)

    async def _execute_job_with_semaphore(self, job_id: str) -> None:
        async with self._semaphore:
            db = SessionLocal()
            try:
                job = db.get(Job, job_id)
                if not job:
                    return
                if job.job_type == "video_generation" and job.project_id:
                    await run_full_video_pipeline(db, job.project_id)
                    job.status = "completed"
                    job.finished_at = datetime.now(timezone.utc)
                    job.result_json = {"project_id": job.project_id}
                    db.commit()
                else:
                    job.status = "completed"
                    job.finished_at = datetime.now(timezone.utc)
                    db.commit()
            except ProviderError as exc:
                job = db.get(Job, job_id)
                if job:
                    job.error_message = f"[{exc.provider}] {exc.message}"
                    if exc.retryable and job.attempts < job.max_attempts:
                        job.status = "queued"
                        db.commit()
                        await asyncio.sleep(min(8, 2 ** job.attempts))
                    else:
                        job.status = "failed"
                        job.finished_at = datetime.now(timezone.utc)
                        db.commit()
            except Exception as exc:
                logger.exception("Job %s failed: %s", job_id, exc)
                job = db.get(Job, job_id)
                if job:
                    job.error_message = str(exc)
                    if job.attempts < job.max_attempts:
                        job.status = "queued"
                        db.commit()
                        await asyncio.sleep(min(8, 2 ** job.attempts))
                    else:
                        job.status = "failed"
                        job.finished_at = datetime.now(timezone.utc)
                        db.commit()
            finally:
                db.close()

    async def _autonomous_script_loop(self) -> None:
        import time

        while self._running:
            try:
                await asyncio.sleep(10)
                now = time.time()
                db = SessionLocal()
                try:
                    enabled_users = (
                        db.query(UserSettings)
                        .filter(UserSettings.autonomous_script_enabled == True)
                        .all()
                    )
                    for us in enabled_users:
                        interval = max(15, int(us.autonomous_script_interval_sec or 120))
                        last = self._last_auto_run.get(us.user_id, 0.0)
                        if now - last < interval:
                            continue
                        self._last_auto_run[us.user_id] = now
                        scripts = await generate_scripts_service(
                            db=db,
                            user_id=us.user_id,
                            prompt=us.autonomous_script_topic or "Roblox viral story",
                            llm_provider_id=us.default_llm_provider or "local_story_engine",
                            batch_count=1,
                            save_to_library=True,
                            source="autonomous",
                        )
                        if scripts:
                            await ws_manager.broadcast_to_user(
                                us.user_id,
                                "autonomous_script_created",
                                {
                                    "script_id": scripts[0].id,
                                    "title": scripts[0].title,
                                    "genre": scripts[0].genre,
                                },
                            )
                finally:
                    db.close()
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.exception("Autonomous script loop error: %s", exc)
                await asyncio.sleep(10)


job_worker = JobWorkerManager()
