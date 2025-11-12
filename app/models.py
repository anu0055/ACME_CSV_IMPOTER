"""
SQLAlchemy 2.0 ORM models for the application.
Uses async declarative base and type annotations.
"""
from sqlalchemy import (
    String,
    Boolean,
    Text,
    Integer,
    DateTime,
    JSON,
    Index,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, validates
from datetime import datetime
from typing import Optional


class Base(DeclarativeBase):
    """Base class for all ORM models"""
    pass


class Product(Base):
    """
    Product model with case-insensitive unique SKU constraint.
    
    Attributes:
        id: Primary key
        sku: Stock Keeping Unit (unique, case-insensitive)
        name: Product name
        description: Product description (optional)
        active: Whether product is active (default True)
        created_at: Timestamp when product was created
        updated_at: Timestamp when product was last updated
    """
    __tablename__ = "products"
    
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    sku: Mapped[str] = mapped_column(String(255), nullable=False)
    sku_normalized: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True
    )
    name: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )
    
    # Indexes
    __table_args__ = (
        # Case-insensitive unique constraint via normalized SKU
        UniqueConstraint(
            "sku_normalized",
            name="uq_products_sku_normalized"
        ),
        # Index for active status filtering
        Index('idx_active', active),
        # Index for name search
        Index('idx_name', name),
    )
    
    @staticmethod
    def normalize_sku(value: str) -> str:
        """Return canonical SKU for uniqueness checks."""
        return value.strip().lower()

    @validates("sku")
    def _set_sku(self, key: str, value: str) -> str:
        normalized = self.normalize_sku(value)
        self.sku_normalized = normalized
        return value.strip()

    def __repr__(self) -> str:
        return f"<Product(id={self.id}, sku='{self.sku}', name='{self.name}')>"


class Webhook(Base):
    """
    Webhook configuration model.
    
    Stores webhook URLs and event types for notification delivery.
    """
    __tablename__ = "webhooks"
    
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    url: Mapped[str] = mapped_column(String(1000), nullable=False)
    event_types: Mapped[list[str]] = mapped_column(
        JSON,
        default=lambda: ["upload_complete"],
        nullable=False
    )
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )
    last_triggered: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )
    
    def __repr__(self) -> str:
        return f"<Webhook(id={self.id}, url='{self.url}', active={self.active})>"


class UploadHistory(Base):
    """
    Track CSV upload history for auditing.
    """
    __tablename__ = "upload_history"
    
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    file_id: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    filename: Mapped[str] = mapped_column(String(500), nullable=False)
    total_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    successful_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    failed_rows: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        server_default='pending'
    )  # pending, processing, completed, failed
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )
    
    def __repr__(self) -> str:
        return f"<UploadHistory(id={self.id}, file_id='{self.file_id}', status='{self.status}')>"
