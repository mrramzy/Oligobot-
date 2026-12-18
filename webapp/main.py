"""Read-only public staging entrypoint; never import private clinical modules."""
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles

BASE = Path(__file__).resolve().parent
app = FastAPI(title="Oligobot Cloud Staging", docs_url=None, redoc_url=None, openapi_url=None)
NOTICE = """<aside id="cloud-preview" style="position:fixed;inset:0 0 auto;z-index:100000;background:#103b43;color:white;padding:9px 16px;text-align:center;font:14px system-ui;line-height:1.6" role="status">
<strong>Oligosoft &middot; Cloud Staging</strong> | نسخه آزمایشی نمایشی؛ بدون پردازش بالینی یا ارسال داده. <a href="/api/v1/health" style="color:#b6f7f0" target="_blank" rel="noopener">وضعیت سرور / Health</a>
</aside><script src="/cloud-preview.js"></script>"""
# Preserve the public UI but prevent application and service-worker network operations.
SCRIPT = """(() => {
const originalFetch = window.fetch.bind(window);
window.fetch = (input, init) => {
 const url = new URL(typeof input === 'string' ? input : input.url, location.origin);
 const method = (init?.method || input?.method || 'GET').toUpperCase();
 if (url.origin === location.origin && url.pathname === '/api/v1/health' && method === 'GET') return originalFetch(input, init);
 return Promise.resolve(new Response(JSON.stringify({success:false,error:{code:503,message:'Clinical services are disabled in public staging'}}),{status:503,headers:{'Content-Type':'application/json'}}));
};
if ('serviceWorker' in navigator) {
 try { navigator.serviceWorker.register = () => Promise.reject(new Error('Disabled in staging')); } catch {}
}
const lock = () => {
 document.querySelectorAll('textarea,input:not([type=checkbox]):not([type=radio]),[contenteditable=true]').forEach(e => { e.disabled=true; e.setAttribute('aria-disabled','true'); e.setAttribute('contenteditable','false'); });
};
document.addEventListener('DOMContentLoaded', () => { lock(); new MutationObserver(lock).observe(document.body,{childList:true,subtree:true}); });
document.addEventListener('submit', e => e.preventDefault(), true);
})();"""


@app.middleware("http")
async def protect(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval' https://cdn.jsdelivr.net https://unpkg.com; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdn.jsdelivr.net; font-src 'self' https://fonts.gstatic.com https://cdn.jsdelivr.net data:; "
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
    return Response(SCRIPT, media_type="application/javascript")


@app.get("/")
@app.get("/index.html")
def index():
    page = (BASE / "src" / "index.html").read_text(encoding="utf-8")
    page = page.replace('<script src="https://telegram.org/js/telegram-web-app.js"></script>', "")
    return HTMLResponse(page.replace("<body>", "<body>" + NOTICE, 1))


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
