"""
Pydantic schemas for request/response validation.
Ensures type safety and automatic API documentation.
"""
from pydantic import BaseModel, Field, field_validator
from datetime import datetime
from typing import Optional


# ============ Product Schemas ============

class ProductBase(BaseModel):
    """Base product schema with common fields"""
    sku: str = Field(..., min_length=1, max_length=255, description="Unique SKU")
    name: str = Field(..., min_length=1, max_length=500, description="Product name")
    description: Optional[str] = Field(None, description="Product description")
    active: bool = Field(True, description="Whether product is active")
    
    @field_validator('sku')
    @classmethod
    def sku_must_not_be_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError('SKU cannot be empty or whitespace')
        return v.strip()


class ProductCreate(ProductBase):
    """Schema for creating a new product"""
    pass


class ProductUpdate(BaseModel):
    """Schema for updating an existing product (all fields optional)"""
    sku: Optional[str] = Field(None, min_length=1, max_length=255)
    name: Optional[str] = Field(None, min_length=1, max_length=500)
    description: Optional[str] = None
    active: Optional[bool] = None


class ProductResponse(ProductBase):
    """Schema for product response (includes DB fields)"""
    id: int
    created_at: datetime
    updated_at: datetime
    
    model_config = {"from_attributes": True}


class ProductListResponse(BaseModel):
    """Paginated list of products"""
    items: list[ProductResponse]
    total: int
    page: int
    per_page: int
    pages: int


# ============ Webhook Schemas ============

class WebhookBase(BaseModel):
    """Base webhook schema"""
    url: str = Field(..., max_length=1000, description="Webhook URL")
    event_types: list[str] = Field(
        default=["upload_complete"],
        description="Event types to trigger webhook"
    )
    active: bool = Field(True, description="Whether webhook is active")


class WebhookCreate(WebhookBase):
    """Schema for creating webhook"""
    pass


class WebhookUpdate(BaseModel):
    """Schema for updating webhook"""
    url: Optional[str] = Field(None, max_length=1000)
    event_types: Optional[list[str]] = None
    active: Optional[bool] = None


class WebhookResponse(WebhookBase):
    """Schema for webhook response"""
    id: int
    created_at: datetime
    last_triggered: Optional[datetime] = None
    
    model_config = {"from_attributes": True}


class WebhookTestResponse(BaseModel):
    """Response from webhook test"""
    status: str
    status_code: Optional[int] = None
    response_time: Optional[float] = None
    error: Optional[str] = None


# ============ Upload Schemas ============

class UploadResponse(BaseModel):
    """Response from CSV upload"""
    task_id: str
    file_id: str
    upload_id: int
    message: str


class ProgressResponse(BaseModel):
    """Real-time progress response"""
    current: int
    total: int
    percentage: int
    status: str


class UploadHistoryResponse(BaseModel):
    """Upload history response"""
    id: int
    file_id: str
    filename: str
    total_rows: int
    successful_rows: int
    failed_rows: int
    status: str
    error_message: Optional[str]
    started_at: datetime
    completed_at: Optional[datetime]
    
    model_config = {"from_attributes": True}


# ============ General Schemas ============

class MessageResponse(BaseModel):
    """Generic message response"""
    message: str
    detail: Optional[str] = None


class ErrorResponse(BaseModel):
    """Error response schema"""
    error: str
    detail: Optional[str] = None
    status_code: int
