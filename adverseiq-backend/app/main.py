"""Stateless synthetic-data API; only explicit public routes are registered."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.responses import JSONResponse
from app.core.config import get_settings
from app.routers import analyze, drugs, export, health, profile


class BodyLimit:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        messages, count = [], 0
        if scope["method"] in {"POST", "PUT", "PATCH"}:
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                count += len(message.get("body", b""))
                limit = (
                    262144
                    if scope.get("path", "").startswith("/api/export/")
                    else get_settings().max_body_bytes
                )
                if count > limit:
                    return await JSONResponse(
                        {"detail": "Request body exceeds the synthetic demo limit"}, 413
                    )(scope, receive, send)
                messages.append(message)
                if not message.get("more_body", False):
                    break

        async def replay():
            return messages.pop(0) if messages else await receive()

        await self.app(scope, replay, send)


app = FastAPI(
    title="AdverseIQ synthetic research prototype",
    version="2.0.0",
    description="Evidence-grounded medication-safety explanations for synthetic cases. No clinical validation or prescribing.",
)
app.add_middleware(BodyLimit)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[v.strip() for v in get_settings().frontend_url.split(",")],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
    expose_headers=["Content-Disposition"],
)
app.include_router(health.router)
for router in [drugs.router, analyze.router, profile.router, export.router]:
    app.include_router(router, prefix="/api")


@app.middleware("http")
async def privacy_headers(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.get("/")
async def root():
    return {
        "message": "AdverseIQ synthetic research prototype",
        "schema_version": "2.0",
    }
