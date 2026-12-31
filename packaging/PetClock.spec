# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for PetClock (onedir GUI build with offline AI model & 3D studio)."""

from pathlib import Path

from PyInstaller.utils.hooks import (
    collect_all,
    collect_data_files,
    collect_dynamic_libs,
)

SPEC_DIR = Path(SPECPATH).resolve()
ROOT = SPEC_DIR.parent

datas = [
    (str(ROOT / "assets"), "assets"),
    # Bundle offline silueta.onnx model inside read-only assets/models/
    (str(ROOT / "data" / "models" / "silueta.onnx"), "assets/models"),
]
binaries = []
hiddenimports = [
    # Dynamically imported pet species rigs (app/pets/__init__.py)
    "app.pets.shiba",
    "app.pets.capybara",
    "app.pets.mink",
    "app.pets.red_panda",
    "app.pets.lop_bunny",
    # Bespoke per-pet dock modules (app/pet_docks/__init__.py)
    "app.pet_docks",
    "app.pet_docks.base",
    "app.pet_docks.juhuali_yise",
    "app.pet_docks.juhuali_normal",
    "app.pet_docks.shiba",
    "app.pet_docks.capybara",
    "app.pet_docks.mink",
    "app.pet_docks.red_panda",
    "app.pet_docks.lop_bunny",
    "app.pet_docks.custom",
    # Bespoke animated exercise alert cards (app/alert_cards/__init__.py)
    "app.alert_cards",
    "app.alert_cards.base",
    "app.alert_cards.lower",
    "app.alert_cards.neck",
    "app.alert_cards.back",
    "app.alert_cards.upper",
    # 3D OpenGL / ModernGL runtime
    "glcontext",
    "glcontext.wgl",
    "moderngl",
    # PyQt6 modules loaded lazily or via signals
    "PyQt6.QtMultimedia",
    "PyQt6.QtTextToSpeech",
    "PyQt6.QtNetwork",
    # ONNX Runtime native extension
    "onnxruntime",
    "onnxruntime.capi.onnxruntime_pybind11_state",
]

for pkg in ("glcontext", "moderngl"):
    p_datas, p_bins, p_hiddens = collect_all(pkg)
    datas += p_datas
    binaries += p_bins
    hiddenimports += p_hiddens

binaries += collect_dynamic_libs("onnxruntime")
datas += collect_data_files("onnxruntime")

excludes = [
    # Dev-only packages
    "edge_tts",
    "aiohttp",
    "yarl",
    "multidict",
    "frozenlist",
    "aiosignal",
    "aiohappyeyeballs",
    "propcache",
    "tabulate",
    "tkinter",
    "_tkinter",
    # Heavy unused Qt modules
    "PyQt6.QtQml",
    "PyQt6.QtQuick",
    "PyQt6.QtQuick3D",
    "PyQt6.QtQuickWidgets",
    "PyQt6.QtDesigner",
    "PyQt6.QtHelp",
    "PyQt6.QtSql",
    "PyQt6.QtPdf",
    "PyQt6.QtPositioning",
    "PyQt6.QtSensors",
    "PyQt6.QtSerialPort",
    "PyQt6.QtTest",
    "PyQt6.QtWebSockets",
    "PyQt6.QtBluetooth",
    "PyQt6.QtNfc",
    "PyQt6.QtSpatialAudio",
    "PyQt6.QtWebEngineCore",
    "PyQt6.QtWebEngineWidgets",
]

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="PetClock",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ROOT / "assets" / "pet_icon.ico"),
    version=str(SPEC_DIR / "version_info.txt"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="PetClock",
)
