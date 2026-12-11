"""
OLIGOBOT WebApp - Static Files Handler (FastAPI)
Serves PWA static files with proper caching headers
"""

import os
from pathlib import Path
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

from .config import settings


# ==========================================
# Configuration
# ==========================================

WEBAPP_DIR = Path(__file__).parent.parent / "public"  # webapp/public
SRC_DIR = Path(__file__).parent.parent / "src"       # webapp/src
STATIC_DIR = WEBAPP_DIR

# Cache control settings
CACHE_CONTROL_IMMUTABLE = "public, max-age=31536000, immutable"  # 1 year
CACHE_CONTROL_STATIC = "public, max-age=86400"  # 1 day
CACHE_CONTROL_NO_CACHE = "no-cache, no-store, must-revalidate"
CACHE_CONTROL_SW = "no-cache, max-age=0, must-revalidate"  # Service worker


# ==========================================
# Static Files Router
# ==========================================

static_router = APIRouter(tags=["Static"])


class StaticFilesMiddleware(BaseHTTPMiddleware):
    """Middleware to add cache headers to static files"""

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)

        path = request.url.path

        # Service worker - no cache
        if path == "/sw.js" or path.endswith("/sw.js"):
            response.headers["Cache-Control"] = CACHE_CONTROL_SW
            response.headers["Service-Worker-Allowed"] = "/"

        # Manifest - no cache
        elif path == "/manifest.json":
            response.headers["Cache-Control"] = CACHE_CONTROL_NO_CACHE

        # HTML files - no cache
        elif path.endswith(".html") or path == "/":
            response.headers["Cache-Control"] = CACHE_CONTROL_NO_CACHE

        # Icons - long cache
        elif path.startswith("/icons/") and (path.endswith(".png") or path.endswith(".ico") or path.endswith(".svg")):
            response.headers["Cache-Control"] = CACHE_CONTROL_IMMUTABLE

        # CSS/JS - medium cache
        elif path.startswith("/css/") or path.startswith("/js/"):
            response.headers["Cache-Control"] = CACHE_CONTROL_STATIC

        # Fonts - long cache
        elif path.startswith("/fonts/") or any(path.endswith(ext) for ext in [".woff", ".woff2", ".ttf", ".eot"]):
            response.headers["Cache-Control"] = CACHE_CONTROL_IMMUTABLE

        # Images - long cache
        elif any(path.endswith(ext) for ext in [".jpg", ".jpeg", ".png", ".webp", ".avif", ".svg", ".gif"]):
            response.headers["Cache-Control"] = CACHE_CONTROL_IMMUTABLE

        return response


@static_router.get("/manifest.json")
async def manifest():
    """Serve PWA manifest"""
    manifest_path = STATIC_DIR / "manifest.json"
    if not manifest_path.exists():
        raise HTTPException(status_code=404, detail="Manifest not found")

    return FileResponse(
        manifest_path,
        media_type="application/manifest+json",
        headers={"Cache-Control": CACHE_CONTROL_NO_CACHE}
    )


@static_router.get("/sw.js")
async def service_worker():
    """Serve Service Worker"""
    sw_path = STATIC_DIR / "sw.js"
    if not sw_path.exists():
        raise HTTPException(status_code=404, detail="Service Worker not found")

    return FileResponse(
        sw_path,
        media_type="application/javascript",
        headers={
            "Cache-Control": CACHE_CONTROL_SW,
            "Service-Worker-Allowed": "/"
        }
    )


@static_router.get("/index.html")
async def index_html():
    """Serve index.html explicitly (used by Service Worker precache)"""
    for candidate in (STATIC_DIR / "index.html", SRC_DIR / "index.html"):
        if candidate.exists():
            return FileResponse(
                candidate,
                media_type="text/html",
                headers={"Cache-Control": CACHE_CONTROL_NO_CACHE}
            )
    raise HTTPException(status_code=404, detail="App not found")


@static_router.get("/offline.html")
async def offline_page():
    """Serve offline fallback page"""
    offline_path = STATIC_DIR / "offline.html"
    if not offline_path.exists():
        raise HTTPException(status_code=404, detail="Offline page not found")

    return FileResponse(
        offline_path,
        media_type="text/html",
        headers={"Cache-Control": CACHE_CONTROL_NO_CACHE}
    )


@static_router.get("/icons/{icon_name}")
async def serve_icon(icon_name: str):
    """Serve PWA icons"""
    icon_path = STATIC_DIR / "icons" / icon_name
    if not icon_path.exists():
        raise HTTPException(status_code=404, detail="Icon not found")

    # Determine media type
    media_type = "image/png"
    if icon_name.endswith(".svg"):
        media_type = "image/svg+xml"
    elif icon_name.endswith(".ico"):
        media_type = "image/x-icon"

    return FileResponse(
        icon_path,
        media_type=media_type,
        headers={"Cache-Control": CACHE_CONTROL_IMMUTABLE}
    )


@static_router.get("/robots.txt")
async def robots_txt():
    """Serve robots.txt"""
    content = """User-agent: *
Allow: /
Disallow: /api/
Disallow: /admin/

Sitemap: https://oligobot.ir/sitemap.xml
"""
    return HTMLResponse(content=content, media_type="text/plain")


# ==========================================
# SPA Fallback (for client-side routing)
# ==========================================

@static_router.get("/{full_path:path}")
async def spa_fallback(full_path: str, request: Request):
    """
    Fallback for SPA client-side routing.
    Serves index.html for all non-API, non-static routes.
    """
    # Skip API routes
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="Not found")

    # Skip static file routes
    static_prefixes = ["css/", "js/", "icons/", "fonts/", "images/", "img/"]
    if any(full_path.startswith(prefix) for prefix in static_prefixes):
        raise HTTPException(status_code=404, detail="Not found")

    # Skip known static files
    if "." in full_path.split("/")[-1]:
        # Has extension, likely a static file that doesn't exist
        raise HTTPException(status_code=404, detail="Not found")

    # Serve index.html for SPA routing
    index_path = STATIC_DIR / "index.html"
    if not index_path.exists():
        # Try src/index.html
        index_path = Path(__file__).parent.parent / "src" / "index.html"

    if not index_path.exists():
        raise HTTPException(status_code=404, detail="App not found")

    return FileResponse(
        index_path,
        media_type="text/html",
        headers={"Cache-Control": CACHE_CONTROL_NO_CACHE}
    )


# ==========================================
# Setup Function
# ==========================================

def setup_static_files(app, webapp_dir: Path = None):
    """
    Setup static files serving for FastAPI app

    Args:
        app: FastAPI application
        webapp_dir: Path to webapp public directory
    """
    global STATIC_DIR, WEBAPP_DIR

    if webapp_dir:
        WEBAPP_DIR = webapp_dir
        STATIC_DIR = webapp_dir

    # Add middleware for cache headers
    app.add_middleware(StaticFilesMiddleware)

    # Mount static directories with fallback to webapp/src in local dev
    css_dir = STATIC_DIR / "css" if (STATIC_DIR / "css").exists() else SRC_DIR / "css"
    js_dir = STATIC_DIR / "js" if (STATIC_DIR / "js").exists() else SRC_DIR / "js"
    icons_dir = STATIC_DIR / "icons"
    fonts_dir = STATIC_DIR / "fonts" if (STATIC_DIR / "fonts").exists() else SRC_DIR / "fonts"
    assets_dir = STATIC_DIR / "assets" if (STATIC_DIR / "assets").exists() else SRC_DIR / "assets"

    if css_dir.exists():
        app.mount("/css", StaticFiles(directory=css_dir), name="css")

    if js_dir.exists():
        app.mount("/js", StaticFiles(directory=js_dir), name="js")

    if icons_dir.exists():
        app.mount("/icons", StaticFiles(directory=icons_dir), name="icons")

    if fonts_dir.exists():
        app.mount("/fonts", StaticFiles(directory=fonts_dir), name="fonts")

    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    # Include static router
    app.include_router(static_router)


# ==========================================
# Export
# ==========================================

__all__ = [
    'static_router',
    'StaticFilesMiddleware',
    'setup_static_files',
    'STATIC_DIR',
    'WEBAPP_DIR'
]