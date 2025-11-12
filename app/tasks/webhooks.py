"""
Celery task that dispatches webhook notifications after uploads complete.
"""
from __future__ import annotations
import time
from datetime import datetime, timezone
from typing import List, Dict, Any

import httpx
from sqlalchemy import select

from app.tasks.celery_app import celery_app
from app.tasks.async_runner import run_async
from app.database import AsyncSessionLocal
from app.models import Webhook, UploadHistory


@celery_app.task(name="tasks.trigger_webhooks")
def trigger_webhooks(upload_history_id: int):
    """Entry point for Celery worker."""
    return run_async(_dispatch_webhooks(upload_history_id))


async def _dispatch_webhooks(upload_history_id: int) -> dict:
    async with AsyncSessionLocal() as session:
        history = await session.get(UploadHistory, upload_history_id)
        if not history:
            return {"status": "ignored", "reason": "upload history not found"}

        stmt = select(Webhook).where(Webhook.active == True)
        result = await session.execute(stmt)
        webhooks = result.scalars().all()

        if not webhooks:
            return {"status": "skipped", "reason": "no active webhooks"}

        payload = {
            "event": "upload_complete",
            "data": {
                "file_id": history.file_id,
                "filename": history.filename,
                "status": history.status,
                "successful_rows": history.successful_rows,
                "failed_rows": history.failed_rows,
                "total_rows": history.total_rows,
                "completed_at": history.completed_at.isoformat() if history.completed_at else None,
            },
        }

    results = await _send_requests(webhooks, payload)
    await _update_last_triggered([item["id"] for item in results if item["dispatched"]])
    return {"status": "completed", "results": results}


async def _send_requests(webhooks: List[Webhook], payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    responses: List[Dict[str, Any]] = []
    async with httpx.AsyncClient(timeout=10.0) as client:
        for hook in webhooks:
            meta = {"id": hook.id, "url": hook.url, "dispatched": False}
            start = time.perf_counter()
            try:
                response = await client.post(hook.url, json=payload)
                meta["status_code"] = response.status_code
                meta["response_time_ms"] = round((time.perf_counter() - start) * 1000, 2)
                meta["dispatched"] = response.is_success
                if not response.is_success:
                    meta["error"] = response.text
            except Exception as exc:  # noqa: B902 - log transport errors
                meta["error"] = str(exc)
                meta["response_time_ms"] = round((time.perf_counter() - start) * 1000, 2)
            responses.append(meta)
    return responses


async def _update_last_triggered(webhook_ids: List[int]):
    if not webhook_ids:
        return
    async with AsyncSessionLocal() as session:
        now = datetime.now(timezone.utc)
        stmt = select(Webhook).where(Webhook.id.in_(webhook_ids))
        result = await session.execute(stmt)
        hooks = result.scalars().all()
        for hook in hooks:
            hook.last_triggered = now
        await session.commit()
