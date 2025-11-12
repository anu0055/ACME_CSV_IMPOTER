from __future__ import annotations

from celery import Task
import csv
import os
import json
import redis
from datetime import datetime, timezone
from typing import Iterable, List, Dict

from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert

from app.tasks.celery_app import celery_app
from app.tasks.webhooks import trigger_webhooks
from app.tasks.async_runner import run_async
from app.config import settings
from app.database import AsyncSessionLocal
from app.models import Product, UploadHistory

MAX_QUERY_PARAMS = 32000
UPSERT_COLUMNS = ("sku", "sku_normalized", "name", "description", "active")

# Redis for progress updates
redis_client = redis.Redis.from_url(
    settings.REDIS_URL,
    decode_responses=True
)


class ProgressTask(Task):
    """Custom task class to track progress."""

    def update_progress(
        self,
        task_id: str,
        current: int,
        total: int,
        status: str,
        detail: str | None = None
    ):
        total = max(total, 0)
        percentage = int((current / total) * 100) if total else 0
        progress_data = {
            'current': current,
            'total': total,
            'percentage': percentage,
            'status': status,
            'detail': detail or status
        }
        redis_client.setex(
            f"task_progress:{task_id}",
            3600,  # Expire after 1 hour
            json.dumps(progress_data)
        )


@celery_app.task(bind=True, base=ProgressTask, name="tasks.process_csv")
def process_csv_task(
    self,
    file_path: str,
    file_id: str,
    original_filename: str,
    upload_history_id: int
):
    """
    Process CSV in chunks to handle 500K rows efficiently.
    Updates progress in real-time via Redis.
    """
    return run_async(
        _process_csv(
            task=self,
            file_path=file_path,
            file_id=file_id,
            original_filename=original_filename,
            upload_history_id=upload_history_id
        )
    )


async def _process_csv(
    task: ProgressTask,
    file_path: str,
    file_id: str,
    original_filename: str,
    upload_history_id: int
) -> dict:
    task_id = task.request.id
    chunk_size = _determine_chunk_size(settings.CSV_CHUNK_SIZE)
    processed = 0
    failed_rows = 0
    total_rows = _count_rows(file_path)

    await _update_history(
        upload_history_id,
        status="processing",
        total_rows=total_rows,
        started_at=datetime.now(timezone.utc)
    )

    task.update_progress(
        task_id,
        0,
        total_rows,
        "processing",
        f"Parsing CSV in batches of {chunk_size} rows..."
    )

    try:
        async for records, skipped in _iter_chunks(file_path, chunk_size):
            if not records:
                failed_rows += skipped
                continue

            await _bulk_upsert(records)
            processed += len(records)
            failed_rows += skipped

            detail = f"Processed {processed}/{total_rows} rows"
            task.update_progress(task_id, processed, total_rows, "processing", detail)

        await _update_history(
            upload_history_id,
            status="completed",
            successful_rows=processed,
            failed_rows=failed_rows,
            completed_at=datetime.now(timezone.utc)
        )

        task.update_progress(task_id, total_rows, total_rows, "completed", "Upload complete")

        # Trigger webhooks asynchronously
        trigger_webhooks.delay(upload_history_id)

        return {
            "status": "success",
            "file_id": file_id,
            "original_filename": original_filename,
            "rows_imported": processed
        }

    except Exception as exc:
        task.update_progress(task_id, processed, total_rows, "failed", str(exc))
        await _update_history(
            upload_history_id,
            status="failed",
            successful_rows=processed,
            failed_rows=total_rows - processed if total_rows else 0,
            error_message=str(exc),
            completed_at=datetime.now(timezone.utc)
        )
        raise
    finally:
        if os.path.exists(file_path):
            os.remove(file_path)


async def _bulk_upsert(records: List[Dict[str, str]]):
    """
    Performs bulk upsert using PostgreSQL's ON CONFLICT.
    10-100x faster than individual inserts.
    """
    if not records:
        return

    # Deduplicate within the chunk to prevent ON CONFLICT from touching
    # the same row twice inside a single INSERT statement.
    deduped: Dict[str, Dict[str, str]] = {}
    for row in records:
        deduped[row["sku_normalized"]] = row
    rows = list(deduped.values())

    async with AsyncSessionLocal() as session:
        stmt = insert(Product).values(rows)
        stmt = stmt.on_conflict_do_update(
            index_elements=[Product.sku_normalized],
            set_={
                'name': stmt.excluded.name,
                'description': stmt.excluded.description,
                'active': stmt.excluded.active,
                'updated_at': func.now()
            }
        )
        await session.execute(stmt)
        await session.commit()


def _count_rows(file_path: str) -> int:
    """Return total data rows (excluding header)."""
    with open(file_path, 'r', encoding='utf-8', errors='ignore') as handle:
        total = sum(1 for _ in handle)
    return max(total - 1, 0)


async def _update_history(history_id: int, **fields):
    """Update UploadHistory with provided fields."""
    async with AsyncSessionLocal() as session:
        history = await session.get(UploadHistory, history_id)
        if not history:
            return
        for key, value in fields.items():
            setattr(history, key, value)
        await session.commit()


async def _iter_chunks(file_path: str, chunk_size: int):
    """
    Yield sanitized product dictionaries in chunks along with skipped counts.
    """
    with open(file_path, 'r', encoding='utf-8', newline='') as reader:
        csv_reader = csv.DictReader(reader)
        batch: List[Dict[str, str]] = []
        skipped = 0

        for row in csv_reader:
            sku = (row.get('sku') or "").strip()
            name = (row.get('name') or "").strip()
            description = (row.get('description') or "").strip() or None

            if not sku or not name:
                skipped += 1
                continue

            batch.append(
                {
                    'sku': sku,
                    'sku_normalized': Product.normalize_sku(sku),
                    'name': name,
                    'description': description,
                    'active': True,
                }
            )

            if len(batch) == chunk_size:
                yield batch, skipped
                batch = []
                skipped = 0

        if batch or skipped:
            yield batch, skipped


def _determine_chunk_size(requested: int) -> int:
    """Clamp chunk size to stay below asyncpg's 32k parameter limit."""
    per_row = len(UPSERT_COLUMNS)
    safe_limit = max(1, MAX_QUERY_PARAMS // per_row)
    return max(1, min(requested or safe_limit, safe_limit))
