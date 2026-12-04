"""Serving the built frontend: static files, with every other non-API path answered by
index.html so the single-page app's client-side routes (/bond/INE..., /crisis) survive a reload."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

INDEX = "index.html"


class SinglePageFiles(StaticFiles):
    async def get_response(self, path: str, scope: Scope) -> Response:
        try:
            return await super().get_response(path, scope)
        except HTTPException as err:
            if err.status_code != 404 or "." in Path(path).name:
                raise
            return await super().get_response(INDEX, scope)


def mount_web(app: FastAPI, directory: Path) -> bool:
    """Mount the built frontend at / when `directory` holds it. Returns whether it did."""
    if not (directory / INDEX).is_file():
        return False
    app.mount("/", SinglePageFiles(directory=directory), name="web")
    return True
