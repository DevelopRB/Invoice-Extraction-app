# -*- mode: python ; coding: utf-8 -*-
"""Windows folder that the desktop installer ships beside Electron."""

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

datas = [
    ("app/extraction/rules.json", "app/extraction"),
    ("templates/SAMPLE.xlsx", "templates"),
    ("../samples", "samples"),
    ("../frontend/dist", "frontend"),
]
datas += collect_data_files("pymupdf")

hidden = []
for package in (
    "uvicorn",
    "app",
    "pdfminer",
    "PIL",
    "openpyxl",
    "sqlalchemy",
    "pydantic",
    "pydantic_settings",
    "dateutil",
):
    try:
        hidden += collect_submodules(package)
    except Exception:
        hidden.append(package)
hidden += ["multipart", "pdfplumber", "pytesseract"]

a = Analysis(
    ["desktop_entry.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="invoice-backend",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="invoice-backend",
)
