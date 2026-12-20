# -*- mode: python ; coding: utf-8 -*-
"""Build desktop and MCP executables together, with a shared _internal directory."""
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_delvewheel_libs_directory, copy_metadata

root = Path(SPECPATH)
icon = root / "scripts" / "app.ico"
soxr_data, soxr_dlls = collect_delvewheel_libs_directory("soxr")
# Static file changes only need a new COLLECT, not another dependency scan.
web = [
    (str(asset.relative_to(root)), str(asset), "DATA")
    for asset in (root / "speechtrace" / "web").rglob("*") if asset.is_file()
]
data = [
    *collect_data_files("soundcard"),
    *copy_metadata("mcp"),
    *copy_metadata("mcp-types"),
    *soxr_data,
]

analysis = Analysis(
    ["ui_entry.py", "mcp_entry.py"],
    datas=data,
    binaries=soxr_dlls,
    hiddenimports=[
        "_cffi_backend", "soxr.soxr_ext", "soundfile", "soundcard",
        "anyio._backends._asyncio", "python_multipart", "uvicorn.loops.asyncio",
        "uvicorn.protocols.http.h11_impl", "uvicorn.lifespan.on",
    ],
    excludes=[
        "faster_whisper", "ctranslate2", "huggingface_hub", "tokenizers", "onnxruntime",
        "torch", "torchvision", "av", "scipy", "matplotlib", "pandas", "polars",
        "playwright", "pytest", "IPython", "notebook", "tkinter", "PIL", "cv2",
        "rich", "pygments", "psutil", "setuptools",
        # PyInstaller appends this to mutable excludes during analysis.
        # Specify it up front to keep subsequent builds' cache keys stable.
        "__main__",
    ],
)
pyz = PYZ(analysis.pure)


def launcher(name, entry, console):
    # Keep every PyInstaller runtime hook, but run only the requested entry point.
    scripts = [
        script for script in analysis.scripts
        if script[0] not in ("ui_entry", "mcp_entry") or script[0] == entry
    ]
    assert any(script[0] == entry for script in scripts)
    return EXE(
        pyz, scripts, name=name, console=console, exclude_binaries=True,
        icon=str(icon) if icon.is_file() else None, upx=False,
    )


desktop = launcher("SpeechTrace", "ui_entry", False)
mcp = launcher("SpeechTrace-MCP", "mcp_entry", True)
examples = [(str(asset.relative_to(root)), str(asset), "DATA")
            for asset in (root / "examples").glob("*.wav")]
COLLECT(desktop, mcp, analysis.binaries, analysis.datas, web, examples, upx=False, name="SpeechTrace")
