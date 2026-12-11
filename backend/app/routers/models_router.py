from __future__ import annotations

from dataclasses import asdict
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import UsageLog, User
from app.providers.registry import list_provider_statuses
from app.security import get_current_user

router = APIRouter(prefix="/api/models", tags=["models"])


@router.get("/providers")
async def get_providers(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    statuses = await list_provider_statuses(db, user.id)
    return [asdict(s) for s in statuses]


@router.get("/usage")
def get_usage(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    logs = (
        db.query(UsageLog)
        .filter(UsageLog.user_id == user.id)
        .order_by(UsageLog.created_at.desc())
        .limit(100)
        .all()
    )
    total_cost = round(sum(l.estimated_cost_usd for l in logs), 4)
    by_provider: dict[str, dict] = {}
    for l in logs:
        bucket = by_provider.setdefault(l.provider, {"calls": 0, "units": 0.0, "cost_usd": 0.0, "failures": 0})
        bucket["calls"] += 1
        bucket["units"] += l.units
        bucket["cost_usd"] = round(bucket["cost_usd"] + l.estimated_cost_usd, 5)
        if l.status != "success":
            bucket["failures"] += 1
    return {
        "total_estimated_cost_usd": total_cost,
        "by_provider": by_provider,
        "recent_logs": [
            {
                "id": l.id,
                "provider": l.provider,
                "operation": l.operation,
                "units": l.units,
                "estimated_cost_usd": l.estimated_cost_usd,
                "status": l.status,
                "details": l.details,
                "created_at": l.created_at.isoformat() if l.created_at else None,
            }
            for l in logs[:30]
        ],
    }
