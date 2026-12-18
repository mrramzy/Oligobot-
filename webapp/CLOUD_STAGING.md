# Enzonic public staging — 2026-12-18

I am using the published experimental 10.5 edition as the base for a read-only deployment preview. This is not Code 98 production or a clinical service. The existing web frontend is served by an isolated FastAPI entry point; no private code, model, index, patient data, credentials, account creation, payments or inference is included. The app offers a real health check and refuses all other API operations with HTTP 503.

## Deployment
- Branch: cloud/enzonic-staging (from public main).
- Root directory: webapp.
- Framework: FastAPI. Install from webapp/requirements.txt. Entry: main:app.
- Local smoke: from webapp, python -m uvicorn main:app --host 127.0.0.1 --port 8000.
- No environment keys required. Do not copy production .env into this deployment.
- Verify /, /api/v1/health, CSS/JS, disabled API routes, and absence of private files.
- Local checks: 3 dedicated tests; 82 full-suite tests passed on the public baseline with the staging entrypoint. Cloud build and browser checks remain separate.
- Rollback: remove the staging deployment or point it back to its last valid build. Main and the existing local WebApp are not modified.

## Next integration gate
Separate the private MLE/retrieval service from the web gateway via a versioned authenticated API. Keep data and credentials on their owner-controlled systems, enforce evidence and abstention, standalone authenticated access, rate limits, audit and retention, and prove text/image parity with synthetic and approved public fixtures before enabling clinical queries.
