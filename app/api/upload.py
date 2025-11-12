"""
File upload and progress tracking endpoints.
Handles CSV upload with real-time progress via Server-Sent Events.
"""
from fastapi import (
    APIRouter,
    UploadFile,
    File,
    HTTPException,
    status,
    Depends,
)
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import aiofiles
import os
import uuid
import json
import asyncio
import redis
from typing import AsyncGenerator

from app.config import settings
from app.database import get_db
from app.models import UploadHistory
from app.tasks.csv_import import process_csv_task
from app.schemas import UploadResponse, UploadHistoryResponse

router = APIRouter()

# Redis client for progress tracking
redis_client = redis.Redis.from_url(
    settings.REDIS_URL,
    decode_responses=True
)
ALLOWED_EXTENSIONS = {ext.lower() for ext in settings.ALLOWED_EXTENSIONS}


@router.post("/upload", response_model=UploadResponse)
async def upload_csv(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db)
):
    """
    Upload CSV file for processing.
    
    Returns task_id immediately for progress tracking.
    Actual processing happens asynchronously via Celery.
    """
    file_ext = os.path.splitext(file.filename)[1].lower()
    if file_ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only CSV files are allowed"
        )
    
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    file_id = str(uuid.uuid4())
    file_path = os.path.join(settings.UPLOAD_DIR, f"{file_id}.csv")
    bytes_written = 0
    
    try:
        async with aiofiles.open(file_path, 'wb') as f:
            while chunk := await file.read(1024 * 1024):  # 1MB chunks
                bytes_written += len(chunk)
                if bytes_written > settings.MAX_UPLOAD_SIZE:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail="File exceeds maximum allowed size"
                    )
                await f.write(chunk)
    except HTTPException:
        if os.path.exists(file_path):
            os.remove(file_path)
        raise
    except Exception as e:
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save file: {str(e)}"
        )
    
    history = UploadHistory(
        file_id=file_id,
        filename=file.filename,
        total_rows=0,
        successful_rows=0,
        failed_rows=0,
        status="uploaded"
    )
    db.add(history)
    await db.commit()
    await db.refresh(history)
    
    # Queue Celery task (non-blocking)
    task = process_csv_task.delay(
        file_path=file_path,
        file_id=file_id,
        original_filename=file.filename,
        upload_history_id=history.id
    )
    
    return UploadResponse(
        task_id=task.id,
        file_id=file_id,
        upload_id=history.id,
        message="Upload started. Track progress below."
    )


@router.get("/progress/{task_id}")
async def stream_progress(task_id: str):
    """
    Server-Sent Events endpoint for real-time progress tracking.
    
    Client connects and receives updates until task completes.
    """
    
    async def event_generator() -> AsyncGenerator[str, None]:
        """Generate SSE events from Redis"""
        try:
            while True:
                # Fetch progress from Redis
                progress_key = f"task_progress:{task_id}"
                progress_data = redis_client.get(progress_key)
                
                if progress_data:
                    data = json.loads(progress_data)
                    
                    # Send progress event
                    yield f"event: progress\n"
                    yield f"data: {json.dumps(data)}\n\n"
                    
                    status_flag = data.get('status', '').lower()
                    if status_flag in {'failed', 'completed'} or data.get('percentage', 0) >= 100:
                        yield f"event: complete\n"
                        payload = {
                            'status': status_flag or 'completed',
                            'detail': data.get('detail')
                        }
                        yield f"data: {json.dumps(payload)}\n\n"
                        break
                else:
                    # Task not started yet
                    yield f"event: progress\n"
                    yield f"data: {json.dumps({'percentage': 0, 'status': 'waiting'})}\n\n"
                
                await asyncio.sleep(1)  # Poll every second
                
        except asyncio.CancelledError:
            # Client disconnected
            print(f"Client disconnected from progress stream: {task_id}")
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # Disable nginx buffering
            "Connection": "keep-alive",
        }
    )


@router.get("/upload-history", response_model=list[UploadHistoryResponse])
async def get_upload_history(
    limit: int = 20,
    db: AsyncSession = Depends(get_db)
):
    """Return recent upload attempts ordered by start time."""
    stmt = (
        select(UploadHistory)
        .order_by(UploadHistory.started_at.desc())
        .limit(limit)
    )
    result = await db.execute(stmt)
    history = result.scalars().all()
    return history
