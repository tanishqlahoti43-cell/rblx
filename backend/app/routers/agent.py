from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AgentRun, Job, User
from app.schemas import AgentRunRequest
from app.security import get_current_user
from app.services.agent_service import approve_and_resume_agent_run, start_agent_run

router = APIRouter(prefix="/api/agent", tags=["agent"])


def _serialize_run(r: AgentRun) -> dict:
    return {
        "id": r.id,
        "instruction": r.instruction,
        "mode": r.mode,
        "topics_json": r.topics_json or [],
        "status": r.status,
        "requires_paid_approval": r.requires_paid_approval,
        "paid_services_requested": r.paid_services_requested or [],
        "approved_paid": r.approved_paid,
        "trace_json": r.trace_json or [],
        "created_project_ids": r.created_project_ids or [],
        "error_message": r.error_message,
        "created_at": r.created_at.isoformat() if r.created_at else None,
        "updated_at": r.updated_at.isoformat() if r.updated_at else None,
    }


@router.get("/runs")
def list_agent_runs(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(AgentRun)
        .filter(AgentRun.user_id == user.id)
        .order_by(AgentRun.created_at.desc())
        .limit(50)
        .all()
    )
    return [_serialize_run(r) for r in rows]


@router.post("/runs")
async def create_agent_run(
    payload: AgentRunRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    run = await start_agent_run(
        db=db,
        user_id=user.id,
        instruction=payload.instruction,
        mode=payload.mode,
        topics=payload.topics,
        aspect_ratio=payload.aspect_ratio,
        llm_provider=payload.llm_provider,
        visual_provider=payload.visual_provider,
        tts_provider=payload.tts_provider,
        paid_approved=payload.paid_approved,
    )
    return _serialize_run(run)


@router.post("/runs/{run_id}/approve")
async def approve_agent_run(
    run_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    run = db.get(AgentRun, run_id)
    if not run or run.user_id != user.id:
        raise HTTPException(status_code=404, detail="Agent run not found.")
    updated = await approve_and_resume_agent_run(db, run)
    return _serialize_run(updated)


@router.get("/jobs")
def list_jobs(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Job)
        .filter(Job.user_id == user.id)
        .order_by(Job.created_at.desc())
        .limit(80)
        .all()
    )
    return [
        {
            "id": j.id,
            "project_id": j.project_id,
            "agent_run_id": j.agent_run_id,
            "job_type": j.job_type,
            "status": j.status,
            "attempts": j.attempts,
            "max_attempts": j.max_attempts,
            "error_message": j.error_message,
            "approval_reason": j.approval_reason,
            "created_at": j.created_at.isoformat() if j.created_at else None,
            "started_at": j.started_at.isoformat() if j.started_at else None,
            "finished_at": j.finished_at.isoformat() if j.finished_at else None,
        }
        for j in rows
    ]
