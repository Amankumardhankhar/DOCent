import gzip
import json
import os
from fastapi import FastAPI, Depends, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from google.api_core.exceptions import ResourceExhausted
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.middleware.gzip import GZipMiddleware
from contextlib import asynccontextmanager
from config import settings
from database import init_db, get_db
from models import Document, QueryHistory
from routers import documents, query, workflow
from session import SessionMiddleware, get_session_id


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

@app.exception_handler(ResourceExhausted)
async def rate_limited(request: Request, exc: ResourceExhausted):
    """Gemini quota exhaustion is a 429, not a server fault.

    Surfacing it as such lets the UI say something true instead of showing a
    generic failure for a condition the user can act on by waiting.
    """
    return JSONResponse(
        status_code=429,
        content={
            "detail": "Gemini rate limit or quota reached. Wait a minute and "
                      "try again, or switch GENERATION_MODEL to a model with "
                      "more free-tier headroom."
        },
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
    index_path = os.path.join(frontend_dist, "index.html")

    @app.get("/", response_class=HTMLResponse)
    async def index(
        request: Request,
        db: AsyncSession = Depends(get_db),
        session_id: str = Depends(get_session_id),
    ):
        """Serve the shell with this session's data already embedded.

        Hosting adds seconds of latency to every request regardless of size,
        and the browser cannot even begin fetching data until the bundle has
        downloaded and run. Shipping documents and history inside the HTML
        turns three sequential round trips into one.
        """
        with open(index_path, encoding="utf-8") as f:
            html = f.read()

        docs = (
            await db.execute(
                select(Document)
                .where(Document.session_id == session_id)
                .order_by(Document.created_at.desc())
            )
        ).scalars().all()

        history = (
            await db.execute(
                select(QueryHistory)
                .where(QueryHistory.session_id == session_id)
                .order_by(QueryHistory.created_at.desc())
                .limit(50)
            )
        ).scalars().all()

        bootstrap = {
            "documents": [
                {
                    "id": d.id,
                    "title": d.title,
                    "file_type": d.file_type,
                    "word_count": d.word_count,
                    "char_count": d.char_count,
                    "summary": d.summary,
                    "keywords": d.keywords or [],
                    "created_at": d.created_at.isoformat(),
                }
                for d in docs
            ],
            "history": [
                {
                    "id": h.id,
                    "query": h.query,
                    "response": h.response,
                    "intent": h.intent,
                    "confidence": h.confidence,
                    "sources": h.sources,
                    "workflow_steps": h.workflow_steps,
                    "created_at": h.created_at.isoformat(),
                }
                for h in history
            ],
        }

        # </script> inside the payload would close the tag early; escaping the
        # slash keeps it inert while staying valid JSON to the parser.
        payload = json.dumps(bootstrap).replace("</", "<\\/")
        html = html.replace(
            "</head>",
            f"<script>window.__DOCENT_BOOTSTRAP__={payload}</script></head>",
            1,
        )

        headers = {"Cache-Control": "no-cache", "Vary": "Accept-Encoding"}
        # The bundle is inlined, so this document is ~350KB. It carries
        # session data and so cannot be cached or pre-compressed; compress it
        # here rather than app-wide, which would buffer the SSE stream.
        if "gzip" in request.headers.get("accept-encoding", "").lower():
            body = gzip.compress(html.encode("utf-8"), 6)
            headers["Content-Encoding"] = "gzip"
            return Response(body, media_type="text/html; charset=utf-8", headers=headers)

        return HTMLResponse(html, headers=headers)

    # Gzip wraps only the static mount, never /api. Compressing the workflow
    # endpoint would buffer the SSE stream and stall the typing effect.
    static_app = GZipMiddleware(
        CachedStaticFiles(directory=frontend_dist, html=True),
        minimum_size=1000,
    )
    app.mount("/", static_app, name="frontend")
