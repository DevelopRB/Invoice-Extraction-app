"""Safe PDF storage. Original names are display-only; disk names are random."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from uuid import uuid4

from app.config import get_settings

_UNSAFE = re.compile(r"[^\w.\- ()]+", re.UNICODE)


def upload_root() -> Path:
    path = Path(get_settings().upload_dir)
    path.mkdir(parents=True, exist_ok=True)
    return path


def export_root() -> Path:
    path = Path(get_settings().export_dir)
    path.mkdir(parents=True, exist_ok=True)
    return path


def display_filename(original: str | None) -> str:
    name = Path(original or "invoice.pdf").name.replace("\x00", "")
    name = _UNSAFE.sub("_", name).strip(" .") or "invoice.pdf"
    if not name.lower().endswith(".pdf"):
        name = f"{name}.pdf"
    return name[:180]


def is_pdf(data: bytes) -> bool:
    head = data[:1024].lstrip(b"\xef\xbb\xbf \t\r\n")
    return head.startswith(b"%PDF")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def store_pdf(data: bytes) -> str:
    stored = f"{uuid4().hex}.pdf"
    (upload_root() / stored).write_bytes(data)
    return stored


def stored_pdf_path(stored_name: str) -> Path:
    path = (upload_root() / Path(stored_name).name).resolve()
    if upload_root().resolve() not in path.parents:
        raise ValueError("Invalid stored file")
    return path


def remove_stored(stored_name: str) -> None:
    path = stored_pdf_path(stored_name)
    if path.exists():
        path.unlink()
