"""Build the Windows x64 browser distribution from CPython and locked binary wheels."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import struct
import subprocess
import tempfile
import tomllib
import urllib.request
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = ROOT / "build" / "portable"
PYTHON_VERSION = "3.14.10"
PYTHON_SOURCE = f"https://www.python.org/ftp/python/{PYTHON_VERSION}/python-{PYTHON_VERSION}-embed-amd64.zip"
# SHA-256 published for "Windows embeddable package (64-bit)" on the PSF release page.
# https://www.python.org/downloads/release/python-31410/
PYTHON_SHA256 = "90905e64a840557d8c1bc4f5b74db3d7ee85e3ffb217611cac1c7813acea4159"
LAUNCHER = """@echo off
setlocal DisableDelayedExpansion
title arche-writer
if not exist "%~dp0app\\runtime\\python.exe" (
  echo Extract the entire ZIP before opening arche-writer.
  pause
  exit /b 1
)
"%~dp0app\\runtime\\python.exe" -B -I -X utf8 "%~dp0app\\open_workspace.py"
if errorlevel 1 (
  echo.
  pause
  exit /b 1
)
"""


def sha256(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def install_runtime(runtime: Path, archive: Path) -> None:
    if sha256(archive) != PYTHON_SHA256:
        raise ValueError("The Windows runtime differs from the published SHA-256.")
    with ZipFile(archive) as source:
        source.extractall(runtime)
    (runtime / "python314._pth").write_text("python314.zip\n.\nLib/site-packages\n", encoding="ascii")
    # No user site, registry import paths, system Python, or pip are needed at runtime.


def verify_x64(path: Path) -> None:
    with path.open("rb") as f:
        head = f.read(64)
        if head[:2] == b"MZ":
            f.seek(struct.unpack_from("<I", head, 60)[0])
            if f.read(6) == b"PE\0\0\x64\x86":
                return
    raise ValueError(f"{path.name} is not a Windows x64 binary")


def build(output: Path, cached_python: Path | None) -> Path:
    version = tomllib.loads((ROOT / "backend/pyproject.toml").read_text())["project"]["version"]
    output.mkdir(parents=True, exist_ok=True)
    source_frontend = ROOT / "frontend/dist"
    if not (source_frontend / "index.html").is_file():
        raise RuntimeError("Build the production frontend first (npm --prefix frontend run build).")
    with tempfile.TemporaryDirectory(prefix="arche-writer-windows-", dir=output) as temporary:
        stage = Path(temporary)
        if cached_python is None:
            cached_python = stage / "python-embed.zip"
            with urllib.request.urlopen(PYTHON_SOURCE, timeout=60) as response, cached_python.open("wb") as target:
                shutil.copyfileobj(response, target)
        bundle = stage / "bundle"
        application = bundle / "app"
        runtime = application / "runtime"
        runtime.mkdir(parents=True)
        install_runtime(runtime, cached_python)
        requirements = stage / "requirements.txt"
        subprocess.run(
            ["uv", "export", "--project", str(ROOT / "backend"), "--frozen", "--no-dev", "--no-emit-project",
             "--format", "requirements.txt", "--output-file", str(requirements)],
            check=True, stdout=subprocess.DEVNULL,
        )
        site = runtime / "Lib/site-packages"
        subprocess.run(
            ["uv", "pip", "install", "--require-hashes", "--only-binary", ":all:", "--link-mode", "copy",
             "--python-platform", "x86_64-pc-windows-msvc", "--python-version", PYTHON_VERSION,
             "--target", str(site), "-r", str(requirements)], check=True,
        )
        # Cross-platform uv can create command wrappers for the build host. This distribution
        # invokes the embedded interpreter directly and never ships those unrelated commands.
        for unwanted in ("bin", "Scripts"):
            if (site / unwanted).is_dir():
                shutil.rmtree(site / unwanted)
        shutil.copytree(ROOT / "backend/src/prose_lab", site / "prose_lab",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        shutil.copytree(source_frontend, application / "frontend")
        shutil.copyfile(Path(__file__).with_name("open_workspace.py"), application / "open_workspace.py")
        shutil.copyfile(ROOT / "THIRD-PARTY-NOTICES.txt", bundle / "THIRD-PARTY-NOTICES.txt")
        shutil.copyfile(ROOT / "LICENSE", bundle / "LICENSE")
        (bundle / "Open arche-writer.cmd").write_bytes(LAUNCHER.replace("\n", "\r\n").encode("ascii"))
        for path in runtime.rglob("*"):
            if path.suffix.lower() in {".exe", ".pyd", ".dll"}:
                verify_x64(path)
        for required in ("_sqlite3.pyd", "_ssl.pyd", "python314.dll", "python.exe"):
            if not (runtime / required).is_file():
                raise RuntimeError(f"The runtime is missing {required}.")
        metadata_files = sorted(site.glob("*.dist-info/METADATA"))
        packages = [p.parent.name.removesuffix(".dist-info") for p in metadata_files]
        manifest = {
            "release": version, "platform": "Windows x64", "python": PYTHON_VERSION,
            "python_source": PYTHON_SOURCE, "python_sha256": PYTHON_SHA256,
            "lock_sha256": sha256(ROOT / "backend/uv.lock"), "locked_packages": packages,
            "frontend": {p.relative_to(source_frontend).as_posix(): sha256(p) for p in sorted(source_frontend.rglob("*"))
                         if p.is_file()},
        }
        (application / "build-info.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        name = f"arche-writer-{version}-windows-x64.zip"
        output_zip = stage / name
        with ZipFile(output_zip, "w", compression=ZIP_DEFLATED, compresslevel=6) as archive:
            for p in sorted(bundle.rglob("*")):
                if p.is_file():
                    archive.write(p, p.relative_to(bundle).as_posix())
        with ZipFile(output_zip) as archive:
            if bad := archive.testzip():
                raise ValueError(f"Corrupt file in generated ZIP: {bad}")
        destination = output / name
        output_zip.replace(destination)
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--python-archive", type=Path, help="Reuse a previously downloaded verified PSF ZIP.")
    options = parser.parse_args()
    artifact = build(options.output.resolve(), options.python_archive)
    print(f"{sha256(artifact)}  {artifact}")
