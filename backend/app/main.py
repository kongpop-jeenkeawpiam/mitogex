from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import admin, auth, compute, health, projects, pubmed, results, shares, uploads
from app.core.config import Settings, get_settings
from app.db.session import SessionLocal, init_db
from app.services.demo_seeder import seed_bootstrap_data


def create_app(custom_settings: Settings | None = None) -> FastAPI:
    settings = custom_settings or get_settings()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        active_settings = custom_settings or get_settings()
        init_db()
        with SessionLocal() as db:
            seed_bootstrap_data(db, active_settings)
        yield

    app = FastAPI(
        title=settings.app_name,
        version="2.0.0",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next) -> Response:
        response: Response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=()",
        )
        if "/results/reports/file/" not in request.url.path:
            response.headers.setdefault("X-Frame-Options", "DENY")
        return response

    api_prefix = "/api"
    app.include_router(health.router, prefix=api_prefix)
    app.include_router(compute.router, prefix=api_prefix)
    app.include_router(auth.router, prefix=api_prefix)
    app.include_router(projects.router, prefix=api_prefix)
    app.include_router(uploads.router, prefix=api_prefix)
    app.include_router(results.router, prefix=api_prefix)
    app.include_router(shares.router, prefix=api_prefix)
    app.include_router(pubmed.router, prefix=api_prefix)
    app.include_router(admin.router, prefix=api_prefix)

    # Optionally serve the built React SPA directly for single-process local runs
    if settings.serve_frontend:
        dist_dir = (settings.mitogex_root_path / "frontend" / "dist").resolve()
        index_html = dist_dir / "index.html"
        if index_html.is_file():
            for subdir in ("assets", "fonts", "images"):
                target = dist_dir / subdir
                if target.is_dir():
                    app.mount(f"/{subdir}", StaticFiles(directory=str(target)), name=f"spa-{subdir}")

            @app.get("/{full_path:path}", include_in_schema=False)
            async def serve_spa(full_path: str) -> FileResponse:
                if full_path.startswith("api/") or full_path == "api":
                    raise HTTPException(status_code=404, detail="API endpoint not found.")
                candidate = (dist_dir / full_path).resolve()
                if candidate.is_file() and dist_dir in candidate.parents:
                    return FileResponse(candidate)
                return FileResponse(index_html)

    return app


app = create_app()
