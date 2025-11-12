"""
Product CRUD API endpoints.
Supports pagination, filtering, sorting, and full CRUD operations.
"""
from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy import select, func, or_, delete
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional

from app.database import get_db
from app.models import Product
from app.schemas import (
    ProductCreate,
    ProductUpdate,
    ProductResponse,
    ProductListResponse,
    MessageResponse
)
from app.config import settings

router = APIRouter()


@router.get("", response_model=ProductListResponse)
async def list_products(
    page: int = Query(1, ge=1, description="Page number"),
    per_page: int = Query(
        settings.DEFAULT_PAGE_SIZE,
        ge=1,
        le=settings.MAX_PAGE_SIZE,
        description="Items per page"
    ),
    search: Optional[str] = Query(None, description="Search in SKU, name, description"),
    sku: Optional[str] = Query(None, description="Filter by SKU"),
    name: Optional[str] = Query(None, description="Filter by name"),
    description: Optional[str] = Query(None, description="Filter by description"),
    active: Optional[bool] = Query(None, description="Filter by active status"),
    sort_by: str = Query("created_at", description="Field to sort by"),
    order: str = Query("desc", pattern="^(asc|desc)$", description="Sort order"),
    db: AsyncSession = Depends(get_db)
):
    """
    List products with pagination, filtering, and sorting.
    
    - **page**: Page number (starts from 1)
    - **per_page**: Number of items per page (max 100)
    - **search**: Search term for SKU, name, or description
    - **active_only**: If true, only return active products
    - **sort_by**: Field to sort by (default: created_at)
    - **order**: Sort order - asc or desc
    """
    # Base query
    stmt = select(Product)
    
    # Apply filters
    if active is not None:
        stmt = stmt.where(Product.active == active)
    
    if search:
        search_pattern = f"%{search}%"
        stmt = stmt.where(
            or_(
                Product.sku.ilike(search_pattern),
                Product.name.ilike(search_pattern),
                Product.description.ilike(search_pattern)
            )
        )

    if sku:
        stmt = stmt.where(Product.sku.ilike(f"%{sku}%"))

    if name:
        stmt = stmt.where(Product.name.ilike(f"%{name}%"))

    if description:
        stmt = stmt.where(Product.description.ilike(f"%{description}%"))
    
    # Count total (before pagination)
    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = await db.scalar(count_stmt)
    
    # Apply sorting
    if hasattr(Product, sort_by):
        order_column = getattr(Product, sort_by)
        stmt = stmt.order_by(
            order_column.desc() if order == "desc" else order_column.asc()
        )
    else:
        # Default to created_at if invalid sort_by
        stmt = stmt.order_by(Product.created_at.desc())
    
    # Apply pagination
    offset = (page - 1) * per_page
    stmt = stmt.limit(per_page).offset(offset)
    
    # Execute query
    result = await db.execute(stmt)
    products = result.scalars().all()
    
    # Calculate total pages
    pages = (total + per_page - 1) // per_page if total > 0 else 0
    
    return ProductListResponse(
        items=products,
        total=total,
        page=page,
        per_page=per_page,
        pages=pages
    )


@router.get("/{product_id}", response_model=ProductResponse)
async def get_product(
    product_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get a single product by ID"""
    product = await db.get(Product, product_id)
    
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with ID {product_id} not found"
        )
    
    return product


@router.post("", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
async def create_product(
    product_data: ProductCreate,
    db: AsyncSession = Depends(get_db)
):
    """
    Create a new product.
    
    SKU uniqueness is enforced (case-insensitive).
    """
    # Check if SKU already exists (case-insensitive)
    normalized_sku = Product.normalize_sku(product_data.sku)
    existing = await db.execute(
        select(Product).where(Product.sku_normalized == normalized_sku)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Product with SKU '{product_data.sku}' already exists"
        )
    
    # Create new product
    product = Product(**product_data.model_dump())
    product.sku = product_data.sku  # Triggers validator to set sku_normalized
    db.add(product)
    await db.commit()
    await db.refresh(product)
    
    return product


@router.put("/{product_id}", response_model=ProductResponse)
async def update_product(
    product_id: int,
    product_data: ProductUpdate,
    db: AsyncSession = Depends(get_db)
):
    """Update an existing product"""
    # Get existing product
    product = await db.get(Product, product_id)
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with ID {product_id} not found"
        )
    
    # Check SKU uniqueness if being updated
    if product_data.sku and product_data.sku != product.sku:
        normalized_sku = Product.normalize_sku(product_data.sku)
        existing = await db.execute(
            select(Product).where(
                Product.sku_normalized == normalized_sku,
                Product.id != product_id
            )
        )
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Product with SKU '{product_data.sku}' already exists"
            )
    
    # Update fields
    update_data = product_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(product, field, value)
    
    await db.commit()
    await db.refresh(product)
    
    return product


@router.delete("/{product_id}", response_model=MessageResponse)
async def delete_product(
    product_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Delete a product by ID"""
    product = await db.get(Product, product_id)
    
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with ID {product_id} not found"
        )
    
    await db.delete(product)
    await db.commit()
    
    return MessageResponse(
        message=f"Product {product_id} deleted successfully"
    )


@router.delete("", response_model=MessageResponse)
async def bulk_delete_products(
    db: AsyncSession = Depends(get_db)
):
    """
    Delete ALL products (STORY 3 - Bulk Delete).
    Use with caution!
    """
    # Count products before deletion
    count_stmt = select(func.count()).select_from(Product)
    total = await db.scalar(count_stmt)
    
    # Delete all products
    stmt = delete(Product)
    await db.execute(stmt)
    await db.commit()
    
    return MessageResponse(
        message=f"Successfully deleted {total} products"
    )
