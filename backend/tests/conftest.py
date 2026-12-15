import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / ".test_data"
if DATA.exists():
    for child in DATA.rglob("*"):
        if child.is_file():
            child.unlink()
DATA.mkdir(parents=True, exist_ok=True)
(DATA / "uploads").mkdir(exist_ok=True)
(DATA / "exports").mkdir(exist_ok=True)

os.environ["DATABASE_URL"] = f"sqlite:///{(DATA / 'test.db').as_posix()}"
os.environ["UPLOAD_DIR"] = str(DATA / "uploads")
os.environ["EXPORT_DIR"] = str(DATA / "exports")
os.environ["SYNC_PROCESSING"] = "1"
os.environ["API_KEY"] = ""
os.environ["SAMPLE_PDF"] = str(DATA / "sample.pdf")
