from __future__ import annotations

from dataclasses import asdict
from typing import Any, Optional
from sqlalchemy.orm import Session

from app.models import Script, UsageLog
from app.providers.base import GeneratedScriptResult
from app.providers.registry import build_llm_provider


def _result_to_script_model(
    user_id: str,
    prompt: str,
    res: GeneratedScriptResult,
    source: str = "manual",
) -> Script:
    scenes_dicts = [asdict(s) for s in res.scenes]
    return Script(
        user_id=user_id,
        title=res.title,
        prompt=prompt,
        genre=res.genre,
        format_type=res.format_type,
        target_duration_sec=res.target_duration_sec,
        hook=res.hook,
        plot_twist=res.plot_twist,
        description=res.description,
        tags=res.tags,
        hashtags=res.hashtags,
        characters=res.characters,
        scenes_json=scenes_dicts,
        full_text=res.full_text,
        source=source,
    )


async def generate_scripts_service(
    db: Session,
    user_id: str,
    prompt: str,
    llm_provider_id: str,
    genre: Optional[str] = None,
    format_type: Optional[str] = None,
    target_duration_sec: Optional[int] = None,
    batch_count: int = 1,
    save_to_library: bool = True,
    source: str = "manual",
) -> list[Script]:
    provider = build_llm_provider(db, user_id, llm_provider_id)

    if batch_count > 1:
        results = await provider.generate_batch_ideas(prompt=prompt, count=batch_count, genre=genre)
    else:
        results = [
            await provider.generate_script(
                prompt=prompt,
                genre=genre,
                format_type=format_type,
                target_duration_sec=target_duration_sec,
            )
        ]

    created: list[Script] = []
    total_units = 0.0
    total_cost = 0.0
    for idx, res in enumerate(results):
        item_prompt = prompt if batch_count == 1 else f"{prompt} [Batch #{idx + 1}]"
        model = _result_to_script_model(user_id, item_prompt, res, source=source)
        total_units += res.units_used
        total_cost += res.estimated_cost_usd
        if save_to_library:
            db.add(model)
        created.append(model)

    db.add(
        UsageLog(
            user_id=user_id,
            provider=llm_provider_id,
            operation="script_batch" if batch_count > 1 else "script_generate",
            units=total_units,
            estimated_cost_usd=round(total_cost, 6),
            status="success",
            details=f"Generated {len(created)} script(s) for '{prompt[:60]}'",
        )
    )
    db.commit()
    if save_to_library:
        for m in created:
            db.refresh(m)
    return created


async def transform_script_service(
    db: Session,
    user_id: str,
    script: Script,
    action: str,
    llm_provider_id: str,
    style_override: Optional[str] = None,
) -> Script:
    provider = build_llm_provider(db, user_id, llm_provider_id)
    script_data: dict[str, Any] = {
        "title": script.title,
        "prompt": script.prompt,
        "genre": script.genre,
        "target_duration_sec": script.target_duration_sec,
        "full_text": script.full_text,
    }
    res = await provider.transform_script(script_data, action=action, style_override=style_override)
    script.title = res.title
    script.genre = res.genre
    script.format_type = res.format_type
    script.target_duration_sec = res.target_duration_sec
    script.hook = res.hook
    script.plot_twist = res.plot_twist
    script.description = res.description
    script.tags = res.tags
    script.hashtags = res.hashtags
    script.characters = res.characters
    script.scenes_json = [asdict(s) for s in res.scenes]
    script.full_text = res.full_text

    db.add(
        UsageLog(
            user_id=user_id,
            provider=llm_provider_id,
            operation=f"script_{action}",
            units=res.units_used,
            estimated_cost_usd=res.estimated_cost_usd,
            status="success",
            details=f"Transformed script {script.id}",
        )
    )
    db.commit()
    db.refresh(script)
    return script
