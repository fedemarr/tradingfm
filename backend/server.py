"""Vercel ASGI entrypoint. All routes remain on the same protected origin."""

from app.main import app

__all__ = ["app"]
