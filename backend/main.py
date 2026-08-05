import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware
from contextlib import asynccontextmanager
from config import settings
from database import init_db
from routers import documents, query, workflow
from session import SessionMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title="DOCent",
    description="AI-Powered Document Question Answering System",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(SessionMiddleware)

allowed_origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(documents.router, prefix="/api")
app.include_router(query.router, prefix="/api")
app.include_router(workflow.router, prefix="/api")


@app.get("/api/health")
async def health():
    return {"status": "ok"}


class CachedStaticFiles(StaticFiles):
    """StaticFiles that tells browsers what is safe to keep.

    Vite fingerprints filenames under /assets/, so those bytes never change
    and can be cached indefinitely — worth a lot when every revalidation
    costs a round trip. index.html must stay fresh, or a cached copy would
    keep pointing at asset hashes from a previous deploy.
    """

    def file_response(self, full_path, stat_result, scope, status_code=200):
        response = super().file_response(full_path, stat_result, scope, status_code)
        if scope.get("path", "").startswith("/assets/"):
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        else:
            response.headers["Cache-Control"] = "no-cache"
        return response


# Serve the built React frontend from the same origin when present (Docker/HF Spaces).
# Skipped during local dev where Vite serves the frontend on its own port.
frontend_dist = os.getenv("FRONTEND_DIST", "/app/frontend_dist")
if os.path.isdir(frontend_dist):
    # Gzip wraps only the static mount, never /api. Compressing the workflow
    # endpoint would buffer the SSE stream and stall the typing effect.
    static_app = GZipMiddleware(
        CachedStaticFiles(directory=frontend_dist, html=True),
        minimum_size=1000,
    )
    app.mount("/", static_app, name="frontend")
