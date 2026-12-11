from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import AgentRun, Job, Project, UserSettings
from app.providers.registry import is_paid_provider
from app.ws_manager import ws_manager


def _parse_topics_from_instruction(instruction: str, mode: str, explicit_topics: list[str]) -> list[str]:
    clean_topics = [t.strip() for t in explicit_topics if t.strip()]
    if clean_topics:
        return clean_topics
    if mode == "batch":
        # Split on newlines or semicolons if user pasted a list
        lines = [line.strip(" -*•\t") for line in instruction.replace(";", "\n").splitlines() if line.strip()]
        if len(lines) > 1:
            return lines[:20]
        return [
            f"{instruction} — Episode 1: The Hidden Secret",
            f"{instruction} — Episode 2: The Unexpected Twist",
            f"{instruction} — Episode 3: The Final Showdown",
        ]
    return [instruction.strip()]


def detect_paid_services(llm_p: str, vis_p: str, tts_p: str) -> list[str]:
    paid = []
    for p in (llm_p, vis_p, tts_p):
        if is_paid_provider(p):
            paid.append(p)
    return paid


async def _append_trace(db: Session, run: AgentRun, step: str, detail: str, status: str = "info") -> None:
    trace = list(run.trace_json or [])
    trace.append(
        {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "step": step,
            "detail": detail,
            "status": status,
        }
    )
    run.trace_json = trace
    db.commit()
    await ws_manager.broadcast_to_user(
        run.user_id,
        "agent_update",
        {
            "agent_run_id": run.id,
            "status": run.status,
            "requires_paid_approval": run.requires_paid_approval,
            "paid_services_requested": run.paid_services_requested,
            "trace": trace,
            "created_project_ids": run.created_project_ids,
        },
    )


async def start_agent_run(
    db: Session,
    user_id: str,
    instruction: str,
    mode: str,
    topics: list[str],
    aspect_ratio: str,
    llm_provider: Optional[str],
    visual_provider: Optional[str],
    tts_provider: Optional[str],
    paid_approved: bool,
) -> AgentRun:
    us = db.query(UserSettings).filter(UserSettings.user_id == user_id).first()
    llm_p = llm_provider or (us.default_llm_provider if us else "local_story_engine")
    vis_p = visual_provider or (us.default_visual_provider if us else "local_roblox_25d")
    tts_p = tts_provider or (us.default_tts_provider if us else "edge_tts")
    max_retries = us.max_retries if us else 3
    auto_paid = bool(us.auto_approve_paid) if us else False

    parsed_topics = _parse_topics_from_instruction(instruction, mode, topics)
    paid_services = detect_paid_services(llm_p, vis_p, tts_p)
    needs_approval = bool(paid_services) and not (paid_approved or auto_paid)

    run = AgentRun(
        user_id=user_id,
        instruction=instruction,
        mode=mode,
        topics_json=parsed_topics,
        status="awaiting_approval" if needs_approval else "running",
        requires_paid_approval=needs_approval,
        paid_services_requested=paid_services,
        approved_paid=not needs_approval,
        trace_json=[
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "step": "Intent Analysis",
                "detail": f"Planned {len(parsed_topics)} video production task(s) using LLM={llm_p}, Visual={vis_p}, TTS={tts_p}, Aspect={aspect_ratio}.",
                "status": "success",
            }
        ],
        created_project_ids=[],
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    if needs_approval:
        await _append_trace(
            db,
            run,
            "Permission Gate",
            f"Paused before invoking paid external provider(s): {', '.join(paid_services)}. Waiting for user approval.",
            status="warning",
        )
        return run

    asyncio.create_task(
        _execute_agent_run_bg(run.id, aspect_ratio, llm_p, vis_p, tts_p, max_retries)
    )
    return run


async def approve_and_resume_agent_run(
    db: Session,
    run: AgentRun,
    aspect_ratio: str = "9:16",
    llm_provider: Optional[str] = None,
    visual_provider: Optional[str] = None,
    tts_provider: Optional[str] = None,
) -> AgentRun:
    us = db.query(UserSettings).filter(UserSettings.user_id == run.user_id).first()
    llm_p = llm_provider or (us.default_llm_provider if us else "local_story_engine")
    vis_p = visual_provider or (us.default_visual_provider if us else "local_roblox_25d")
    tts_p = tts_provider or (us.default_tts_provider if us else "edge_tts")
    max_retries = us.max_retries if us else 3

    run.approved_paid = True
    run.requires_paid_approval = False
    run.status = "running"
    db.commit()
    await _append_trace(db, run, "Approval Granted", "User approved external service usage. Resuming autonomous execution.", "success")

    asyncio.create_task(
        _execute_agent_run_bg(run.id, aspect_ratio, llm_p, vis_p, tts_p, max_retries)
    )
    return run


async def _execute_agent_run_bg(
    run_id: str,
    aspect_ratio: str,
    llm_p: str,
    vis_p: str,
    tts_p: str,
    max_retries: int,
) -> None:
    db = SessionLocal()
    try:
        run = db.get(AgentRun, run_id)
        if not run:
            return

        project_ids: list[str] = []
        job_ids: list[str] = []

        for idx, topic in enumerate(run.topics_json or [], start=1):
            project = Project(
                user_id=run.user_id,
                title=topic[:90],
                prompt=topic,
                genre="funny",
                style="roleplay",
                aspect_ratio=aspect_ratio,
                status="queued",
                current_stage="queued",
                progress=0,
                llm_provider=llm_p,
                visual_provider=vis_p,
                tts_provider=tts_p,
            )
            db.add(project)
            db.commit()
            db.refresh(project)

            job = Job(
                user_id=run.user_id,
                project_id=project.id,
                agent_run_id=run.id,
                job_type="video_generation",
                status="queued",
                max_attempts=max(1, max_retries),
                payload_json={"topic": topic},
            )
            db.add(job)
            db.commit()
            db.refresh(job)

            project_ids.append(project.id)
            job_ids.append(job.id)
            run.created_project_ids = list(project_ids)
            await _append_trace(
                db,
                run,
                f"Queued Video #{idx}",
                f"Created project '{project.title}' (ID: {project.id[:8]}) and queued production job.",
                "info",
            )

        # Monitor queued jobs until all complete or permanently fail
        while True:
            await asyncio.sleep(2.0)
            db.expire_all()
            jobs = [db.get(Job, jid) for jid in job_ids]
            jobs = [j for j in jobs if j is not None]
            done = [j for j in jobs if j.status in ("completed", "failed", "cancelled")]
            if len(done) >= len(jobs):
                failed = [j for j in jobs if j.status == "failed"]
                if failed:
                    run.status = "failed"
                    run.error_message = "; ".join(f"{j.project_id[:8]}: {j.error_message}" for j in failed)
                    await _append_trace(
                        db,
                        run,
                        "Production Failure Detected",
                        f"{len(failed)} job(s) exhausted {max_retries} retries: {run.error_message}",
                        "error",
                    )
                else:
                    run.status = "completed"
                    await _append_trace(
                        db,
                        run,
                        "All Productions Completed",
                        f"Successfully produced {len(jobs)} complete video(s) with synced voiceovers, subtitles, and music.",
                        "success",
                    )
                break
    except Exception as exc:
        run = db.get(AgentRun, run_id)
        if run:
            run.status = "failed"
            run.error_message = str(exc)
            await _append_trace(db, run, "Agent Error", str(exc), "error")
    finally:
        db.close()
