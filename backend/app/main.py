"""Invoice Data Extractor API."""

from __future__ import annotations

import logging
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import api
from app.config import REPO_ROOT, get_settings
from app.database import Base, engine, upgrade_schema
from app.extraction.sample_invoice import write_sample
from app.services.processor import shutdown_workers
from app.services.storage import export_root, upload_root

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("invoice_extractor")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    upload_root()
    export_root()
    database_path = get_settings().database_url.removeprefix("sqlite:///")
    if database_path and not database_path.startswith(":"):
        Path(database_path).parent.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)
    upgrade_schema()
    sample = Path(get_settings().sample_pdf)
    try:
        sample.parent.mkdir(parents=True, exist_ok=True)
        if not sample.exists():
            write_sample(sample)
    except Exception:
        logger.exception("sample pdf was not created")
    yield
    shutdown_workers()


app = FastAPI(title="Invoice Data Extractor", version="1.0.5", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition", "X-Row-Count"],
)
app.include_router(api)


def _frontend_dir() -> Path | None:
    candidates: list[Path] = []
    configured = os.environ.get("INVOICE_STATIC_DIR", "").strip()
    if configured:
        candidates.append(Path(configured))
    if getattr(sys, "frozen", False):
        candidates.append(Path(getattr(sys, "_MEIPASS")) / "frontend")
    candidates.append(REPO_ROOT / "frontend" / "dist")
    for folder in candidates:
        if (folder / "index.html").is_file():
            return folder
    return None


def _mount_frontend(application: FastAPI) -> None:
    """Serve the built desk UI from the same local server the desktop app opens."""
    folder = _frontend_dir()
    if folder is None:
        return
    assets = folder / "assets"
    if assets.is_dir():
        application.mount("/assets", StaticFiles(directory=assets), name="assets")

    @application.get("/", include_in_schema=False)
    def desktop_index():
        return FileResponse(folder / "index.html", headers={"Cache-Control": "no-cache"})

    @application.get("/{full_path:path}", include_in_schema=False)
    def desktop_asset(full_path: str):
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found.")
        root = folder.resolve()
        candidate = (folder / full_path).resolve()
        if not candidate.is_relative_to(root):
            raise HTTPException(status_code=404, detail="Not found.")
        if candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(folder / "index.html", headers={"Cache-Control": "no-cache"})


_mount_frontend(app)
