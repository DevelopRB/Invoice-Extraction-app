"""Entry point for the desktop build.

Environment is set before the app imports so invoice files stay in the
user's app data folder, not inside Program Files.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def _prepare() -> None:
    frozen = getattr(sys, "frozen", False)
    data_dir = os.environ.get("INVOICE_DATA_DIR", "").strip()
    if frozen or data_dir:
        data = Path(data_dir or (Path.home() / "AppData" / "Roaming" / "Invoice Data Extractor"))
        data.mkdir(parents=True, exist_ok=True)
        (data / "uploads").mkdir(exist_ok=True)
        (data / "exports").mkdir(exist_ok=True)
        os.environ.setdefault("DATABASE_URL", f"sqlite:///{(data / 'invoices.db').as_posix()}")
        os.environ.setdefault("UPLOAD_DIR", str(data / "uploads"))
        os.environ.setdefault("EXPORT_DIR", str(data / "exports"))
    if not frozen:
        return
    bundle = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    sample = bundle / "samples" / "vellichorbindings-4276859948.pdf"
    if sample.is_file():
        os.environ.setdefault("SAMPLE_PDF", str(sample))


def main() -> None:
    _prepare()
    import uvicorn

    from app.main import app

    port = int(os.environ.get("INVOICE_PORT", "8765"))
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="info")


if __name__ == "__main__":
    main()
