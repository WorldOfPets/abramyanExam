"""ASGI entry point for ``uvicorn app.asgi:app`` and production deploys."""

from __future__ import annotations

from app.main import create_app

app = create_app()
