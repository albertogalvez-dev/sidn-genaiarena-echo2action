"""FastAPI entrypoint for Echo2Action / FeedBack2Action backend."""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import __version__
from .api import dashboard as dashboard_api
from .api import pipeline as pipeline_api
from .settings import get_settings


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(
        title="Echo2Action Backend",
        description="From customer feedback to prioritized CX/Marketing/Retention actions.",
        version=__version__,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=s.allow_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(dashboard_api.router)
    app.include_router(pipeline_api.router)

    @app.get("/")
    def root():
        return {
            "service": "echo2action-backend",
            "version": __version__,
            "docs": "/docs",
            "use_bigquery": s.use_bigquery,
        }

    return app


app = create_app()
