"""
FastAPI application entry point.
Configures middleware, routes, and startup/shutdown events.
"""
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import os

from app.config import settings
from app.database import engine
from app.models import Base
from app.api import products, upload, webhooks


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for startup and shutdown events.
    """
    # Startup
    print(f"Starting {settings.APP_NAME} v{settings.APP_VERSION}")
    
    # Create upload directory
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    
    # Create database tables (in production, use Alembic migrations)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    print("Database tables created/verified")
    print(f"Upload directory: {settings.UPLOAD_DIR}")
    
    yield
    
    # Shutdown
    print("Shutting down application")
    await engine.dispose()
    print("Database connections closed")


# Initialize FastAPI app
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="CSV Import System for Acme Inc.",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    lifespan=lifespan
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Include API routers
app.include_router(
    products.router,
    prefix="/api/products",
    tags=["Products"]
)
app.include_router(
    upload.router,
    prefix="/api",
    tags=["Upload"]
)
app.include_router(
    webhooks.router,
    prefix="/api/webhooks",
    tags=["Webhooks"]
)


# Root endpoint
@app.get("/")
async def root():
    """Root endpoint - redirect to upload UI"""
    return {
        "message": f"Welcome to {settings.APP_NAME}",
        "version": settings.APP_VERSION,
        "docs": "/api/docs",
        "upload_ui": "/static/index.html"
    }


# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check for monitoring and load balancers"""
    return {
        "status": "healthy",
        "version": settings.APP_VERSION
    }


# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Catch-all exception handler for graceful error responses"""
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": str(exc) if settings.DEBUG else "An error occurred"
        }
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG
    )