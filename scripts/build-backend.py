#!/usr/bin/env python3
"""Build a self-contained API runtime; model weights are deliberately excluded."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
PYINSTALLER_VERSION = "6.22.3"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-mlx", action="store_true", help="Include the Apple Silicon writing runtime, but no model weights")
    parser.add_argument("--python", default="3.12", help="uv Python version for the build")
    args = parser.parse_args()
    if args.with_mlx and (platform.system() != "Darwin" or platform.machine() != "arm64"):
        parser.error("The MLX desktop runtime must be built on Apple Silicon macOS.")
    build_dir = ROOT / "build"
    build_dir.mkdir(exist_ok=True)
    entry = build_dir / "arche_writing_entry.py"
    entry.write_text("from multiprocessing import freeze_support\nfrom prose_lab.__main__ import main\nif __name__ == '__main__':\n    freeze_support()\n    main()\n", encoding="utf-8")
    command = ["uv", "run", "--python", args.python, "--project", str(ROOT / "backend"), "--locked", "--no-dev"]
    if args.with_mlx:
        command += ["--extra", "mlx"]
    command += ["--with", f"pyinstaller=={PYINSTALLER_VERSION}", "python", "-m", "PyInstaller",
                "--noconfirm", "--clean", "--onedir", "--name", "arche-writing-api",
                "--distpath", str(build_dir / "backend"), "--workpath", str(build_dir / "pyinstaller"),
                "--specpath", str(build_dir), "--paths", str(ROOT / "backend" / "src"),
                "--add-data", str(ROOT / "backend" / "src" / "prose_lab") + ":prose_lab",
                "--collect-submodules", "prose_lab", "--collect-all", "uvicorn",
                "--collect-data", "docx", "--collect-data", "certifi",
                "--copy-metadata", "arche-writing-api"]
    if args.with_mlx:
        for package in ["mlx", "mlx_lm", "tokenizers", "safetensors", "huggingface_hub"]:
            command += ["--collect-all", package]
        command += ["--collect-submodules", "transformers", "--collect-data", "transformers"]
        for distribution in ["mlx", "mlx-lm", "transformers", "tokenizers", "safetensors", "huggingface-hub", "numpy"]:
            command += ["--recursive-copy-metadata", distribution]
        for package in ["torch", "tensorflow", "jax", "flax", "matplotlib", "pandas", "IPython", "pytest"]:
            command += ["--exclude-module", package]
    command.append(str(entry))
    env = dict(os.environ)
    # An isolated build environment avoids changing an active development server's venv.
    env["UV_PROJECT_ENVIRONMENT"] = str(build_dir / ".venv-api")
    env["HF_HUB_OFFLINE"] = "1"
    subprocess.run(command, cwd=ROOT, env=env, check=True)
    executable = build_dir / "backend" / "arche-writing-api" / ("arche-writing-api.exe" if os.name == "nt" else "arche-writing-api")
    if args.with_mlx:
        # PyInstaller also relocates libmlx.dylib to _internal. MLX resolves its
        # Metal kernel library beside the loaded dylib, not the Python package.
        # Keep a kernel copy at both valid load locations.
        metal_library = executable.parent / "_internal" / "mlx" / "lib" / "mlx.metallib"
        if not metal_library.is_file():
            raise RuntimeError("The packaged MLX runtime is missing mlx.metallib.")
        shutil.copy2(metal_library, executable.parent / "_internal" / "mlx.metallib")
    doctor = None
    minimum_macos = None
    if args.with_mlx:
        native_info = subprocess.check_output(["otool", "-l", str(executable.parent / "_internal" / "mlx" / "lib" / "libmlx.dylib")], text=True)
        match = re.search(r"\bminos\s+([0-9.]+)", native_info)
        if not match:
            raise RuntimeError("Cannot verify the bundled MLX library's macOS minimum.")
        minimum_macos = match.group(1)
        app_minimum = json.loads((ROOT / "desktop" / "package.json").read_text())["build"]["mac"]["minimumSystemVersion"]
        if tuple(map(int, app_minimum.split("."))) < tuple(map(int, minimum_macos.split("."))):
            raise RuntimeError(f"Desktop minimumSystemVersion must be at least {minimum_macos} for this MLX wheel.")
        probe = subprocess.run([str(executable), "--doctor"], cwd=build_dir, capture_output=True,
                               text=True, timeout=60, check=True)
        doctor = json.loads(probe.stdout.strip().splitlines()[-1])
        if not doctor.get("ok") or not doctor.get("frozen"):
            raise RuntimeError("The frozen MLX runtime failed its native-operation check.")
    source_hash = hashlib.sha256()
    for source in sorted((ROOT / "backend" / "src").rglob("*.py")):
        source_hash.update(str(source.relative_to(ROOT)).encode())
        source_hash.update(source.read_bytes())
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    dirty = bool(subprocess.check_output(["git", "status", "--porcelain", "--", "backend", "scripts/build-backend.py"], cwd=ROOT, text=True).strip())
    manifest = {"python": args.python, "platform": platform.system(), "architecture": platform.machine(),
                "pyinstaller": PYINSTALLER_VERSION, "mlx_runtime": args.with_mlx,
                "minimum_macos": minimum_macos,
                "runtime_doctor": doctor, "backend_source_sha256": source_hash.hexdigest(),
                "uv_lock_sha256": hashlib.sha256((ROOT / "backend" / "uv.lock").read_bytes()).hexdigest(),
                "source_git_revision": revision, "source_tree_dirty": dirty,
                "model_weights_bundled": False, "executable": str(executable.relative_to(ROOT))}
    (executable.parent / "runtime-build.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Backend ready: {executable}")


if __name__ == "__main__":
    main()
