"""Read-only public staging entrypoint; never import private clinical modules."""
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles

BASE = Path(__file__).resolve().parent
app = FastAPI(title="Oligobot Cloud Staging", docs_url=None, redoc_url=None, openapi_url=None)
# Staging uses a self-contained UI, with no external scripts or clinical network calls.


@app.middleware("http")
async def protect(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self'; font-src 'self'; "
        "img-src 'self' data: blob:; connect-src 'self'; frame-src 'none'; object-src 'none'; worker-src 'none'; "
        "form-action 'none'; base-uri 'none'; frame-ancestors 'none'"
    )
    return response


@app.get("/api/v1/health")
def health():
    return {"status": "ok", "environment": "cloud-staging", "version": "10.5.0",
            "mode": "read-only-preview", "clinical_rag": "disabled", "llm": "disabled",
            "uploads": "disabled", "authentication": "disabled", "payments": "disabled"}


@app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"])
def unavailable(path: str):
    return JSONResponse({"success": False, "error": {"code": 503, "message": "Clinical services disabled in public staging"}}, status_code=503)


@app.get("/cloud-preview.js")
def preview_script():
    from fastapi.responses import Response
    return Response((BASE / "src" / "js" / "staging.js").read_text(encoding="utf-8"), media_type="application/javascript")


@app.get("/")
@app.get("/index.html")
def index():
    return HTMLResponse((BASE / "src" / "staging.html").read_text(encoding="utf-8"))


@app.get("/manifest.json")
def manifest():
    return FileResponse(BASE / "public" / "manifest.json")


@app.get("/robots.txt")
def robots():
    from fastapi.responses import PlainTextResponse
    return PlainTextResponse("User-agent: *\nDisallow: /\n")


for name, folder in (("css", BASE / "src" / "css"), ("js", BASE / "src" / "js"), ("icons", BASE / "public" / "icons"), ("assets", BASE / "src" / "assets")):
    if folder.is_dir():
        app.mount("/" + name, StaticFiles(directory=folder), name=name)