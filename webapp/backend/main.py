"""
OLIGOBOT WebApp - FastAPI Main Application
Entry point for the WebApp backend API
"""

import os
from contextlib import asynccontextmanager
from release import VERSION
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse

from .config import settings
from .webapp_api import router as webapp_router
from .static_files import setup_static_files, static_router
from .auth import security


# ==========================================
# Lifespan Events
# ==========================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events"""
    # Startup
    print(f"[OLIGOBOT] Starting WebApp v{VERSION}")
    print(f"[OLIGOBOT] Environment: {settings.ENVIRONMENT}")

    # Initialize services
    from ..services.user_service import UserService
    from ..services.subscription_service import SubscriptionService

    user_service = UserService()
    await user_service.initialize()

    sub_service = SubscriptionService()
    await sub_service.initialize()

    print("[OLIGOBOT] Services initialized")

    yield

    # Shutdown
    print("[OLIGOBOT] Shutting down WebApp")


# ==========================================
# Create FastAPI App
# ==========================================

app = FastAPI(
    title="OLIGOBOT WebApp API",
    description="AI-powered clinical laboratory knowledge engine - WebApp Backend",
    version=VERSION,
    docs_url="/api/docs" if settings.ENVIRONMENT != "production" else None,
    redoc_url="/api/redoc" if settings.ENVIRONMENT != "production" else None,
    openapi_url="/api/openapi.json" if settings.ENVIRONMENT != "production" else None,
    lifespan=lifespan
)

# ==========================================
# Middleware
# ==========================================

# CORS for Telegram WebApp
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["X-Total-Count", "X-Page-Count"]
)

# Gzip compression
app.add_middleware(GZipMiddleware, minimum_size=1000)


# Custom middleware for request logging
@app.middleware("http")
async def log_requests(request: Request, call_next):
    import time
    start_time = time.time()

    # Process request
    response = await call_next(request)

    # Log
    process_time = time.time() - start_time
    if settings.ENVIRONMENT != "production" or process_time > 1.0:
        print(f"[OLIGOBOT] {request.method} {request.url.path} - {response.status_code} - {process_time:.3f}s")

    # Add timing header
    response.headers["X-Process-Time"] = str(process_time)

    return response


# ==========================================
# Exception Handlers
# ==========================================

from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": {
                "code": exc.status_code,
                "message": exc.detail,
                "path": str(request.url.path)
            }
        }
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "success": False,
            "error": {
                "code": 422,
                "message": "Validation error",
                "details": exc.errors(),
                "path": str(request.url.path)
            }
        }
    )

@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    import traceback
    traceback.print_exc()

    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": {
                "code": 500,
                "message": "Internal server error" if settings.ENVIRONMENT == "production" else str(exc),
                "path": str(request.url.path)
            }
        }
    )


# ==========================================
# Include Routers
# ==========================================

# API routes
app.include_router(webapp_router, prefix="")

# Static files (includes SPA fallback)
setup_static_files(app)


# ==========================================
# Root Endpoints
# ==========================================

@app.get("/")
async def root():
    """Root endpoint - serves index.html via static files"""
    from pathlib import Path
    from fastapi.responses import FileResponse
    candidates = [
        Path(settings.WEBAPP_PUBLIC_DIR) / "index.html",
        Path(settings.WEBAPP_SRC_DIR) / "index.html",
        Path(__file__).resolve().parent.parent / "public" / "index.html",
        Path(__file__).resolve().parent.parent / "src" / "index.html",
    ]
    for index_path in candidates:
        if index_path.exists():
            return FileResponse(index_path, media_type="text/html")
    return {"message": "OLIGOBOT WebApp API", "version": VERSION, "docs": "/api/docs"}


@app.get("/api")
async def api_root():
    """API root endpoint"""
    return {
        "name": "OLIGOBOT WebApp API",
        "version": VERSION,
        "description": "AI-powered clinical laboratory knowledge engine",
        "docs": "/api/docs",
        "health": "/api/v1/health"
    }


# ==========================================
# Development Server
# ==========================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "webapp.backend.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.ENVIRONMENT == "development",
        log_level="info"
    )