"""
Webhook management API endpoints.
Allows creating, updating, testing, and deleting webhook configurations.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import httpx
import time

from app.database import get_db
from app.models import Webhook
from app.schemas import (
    WebhookCreate,
    WebhookUpdate,
    WebhookResponse,
    WebhookTestResponse,
    MessageResponse
)

router = APIRouter()


@router.get("", response_model=list[WebhookResponse])
async def list_webhooks(
    active_only: bool = False,
    db: AsyncSession = Depends(get_db)
):
    """List all webhooks"""
    stmt = select(Webhook)
    
    if active_only:
        stmt = stmt.where(Webhook.active == True)
    
    result = await db.execute(stmt.order_by(Webhook.created_at.desc()))
    webhooks = result.scalars().all()
    
    return webhooks


@router.get("/{webhook_id}", response_model=WebhookResponse)
async def get_webhook(
    webhook_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get webhook by ID"""
    webhook = await db.get(Webhook, webhook_id)
    
    if not webhook:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Webhook {webhook_id} not found"
        )
    
    return webhook


@router.post("", response_model=WebhookResponse, status_code=status.HTTP_201_CREATED)
async def create_webhook(
    webhook_data: WebhookCreate,
    db: AsyncSession = Depends(get_db)
):
    """Create new webhook configuration"""
    webhook = Webhook(**webhook_data.model_dump())
    db.add(webhook)
    await db.commit()
    await db.refresh(webhook)
    
    return webhook


@router.put("/{webhook_id}", response_model=WebhookResponse)
async def update_webhook(
    webhook_id: int,
    webhook_data: WebhookUpdate,
    db: AsyncSession = Depends(get_db)
):
    """Update webhook configuration"""
    webhook = await db.get(Webhook, webhook_id)
    
    if not webhook:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Webhook {webhook_id} not found"
        )
    
    # Update fields
    update_data = webhook_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(webhook, field, value)
    
    await db.commit()
    await db.refresh(webhook)
    
    return webhook


@router.delete("/{webhook_id}", response_model=MessageResponse)
async def delete_webhook(
    webhook_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Delete webhook"""
    webhook = await db.get(Webhook, webhook_id)
    
    if not webhook:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Webhook {webhook_id} not found"
        )
    
    await db.delete(webhook)
    await db.commit()
    
    return MessageResponse(message=f"Webhook {webhook_id} deleted successfully")


@router.post("/{webhook_id}/test", response_model=WebhookTestResponse)
async def test_webhook(
    webhook_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Test webhook by sending a sample payload.
    Returns response status and timing.
    """
    webhook = await db.get(Webhook, webhook_id)
    
    if not webhook:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Webhook {webhook_id} not found"
        )
    
    # Prepare test payload
    payload = {
        "event": "test",
        "data": {
            "message": "This is a test webhook",
            "webhook_id": webhook_id
        }
    }
    
    # Send request and measure time
    start_time = time.time()
    
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(webhook.url, json=payload)
            response_time = time.time() - start_time
            
            return WebhookTestResponse(
                status="success",
                status_code=response.status_code,
                response_time=round(response_time, 3)
            )
    except httpx.TimeoutException:
        return WebhookTestResponse(
            status="error",
            error="Request timed out after 10 seconds"
        )
    except Exception as e:
        return WebhookTestResponse(
            status="error",
            error=str(e)
        )