"""Vercel and ASGI entrypoint exposing the FastAPI `app` at backend root."""

from app.main import app

__all__ = ["app"]
