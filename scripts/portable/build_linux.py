"""Build a self-contained Debian desktop package with the prebuilt web UI.

Build the Vue frontend first, then run: uv run --no-project --python 3.13
scripts/portable/build_linux.py [amd64|arm64]. Requires uv and dpkg-deb
or a local Docker engine. Only public CPython archives and locked wheels
are downloaded. User profiles, keys and model files stay outside the package.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import tarfile
import tomllib
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from urllib.parse import quote
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "build" / "portable"
PYTHON = "3.13.18"
RELEASE = "20261124"
# Upstream SHA256SUMS from astral-sh/python-build-standalone's 20261124 release.
TARGETS = {
    "amd64": (
        "x86_64",
        "b56ceb4fc1d8f0c49b7bd4dc91cd176bad7b86a88b9fc509bae6b10b3ee36692",
    ),
    "arm64": (
        "aarch64",
        "300d388cef58ff23f101e1a41512dc51db9adae136b138c61af9ae1b1d9703a7",
    ),
}


def python_archive(machine: str, digest: str) -> Path:
    filename = f"cpython-{PYTHON}+{RELEASE}-{machine}-unknown-linux-gnu-install_only_stripped.tar.gz"
    cache = OUTPUT / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    archive = cache / filename
    if archive.is_file():
        with archive.open("rb") as source:
            if hashlib.file_digest(source, "sha256").hexdigest() == digest:
                return archive
    url = f"https://github.com/astral-sh/python-build-standalone/releases/download/{RELEASE}/{quote(filename)}"
    with NamedTemporaryFile(dir=cache, delete=False) as partial:
        try:
            with urlopen(url, timeout=90) as response:
                shutil.copyfileobj(response, partial)
            partial.close()
            path = Path(partial.name)
            with path.open("rb") as source:
                if hashlib.file_digest(source, "sha256").hexdigest() != digest:
                    raise ValueError(f"CPython checksum mismatch for {machine}")
            path.replace(archive)
        finally:
            Path(partial.name).unlink(missing_ok=True)
    return archive


def write_text(path: Path, content: str, mode: int = 0o644) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    path.chmod(mode)


def build(arch: str, output_dir: Path) -> None:
    machine, digest = TARGETS[arch]
    frontend = ROOT / "frontend/dist"
    if not (frontend / "index.html").is_file():
        raise ValueError("Build the frontend with npm run build in frontend/ first.")
    version = tomllib.loads((ROOT / "backend/pyproject.toml").read_text())["project"][
        "version"
    ]
    archive = python_archive(machine, digest)
    output_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=f".linux-{arch}-", dir=output_dir) as work:
        stage = Path(work)
        pkg = stage / "pkg"
        install = pkg / "opt/arche-writer"
        install.mkdir(parents=True)
        with tarfile.open(archive, "r:gz") as tf:
            # Linux terminfo aliases differ only by case. The browser application
            # never uses curses. Leaving the aliases out also supports APFS build hosts.
            entries = (
                item
                for item in tf
                if not item.name.startswith("python/share/terminfo/")
            )
            tf.extractall(install, members=entries, filter="data")
        runtime = install / "runtime"
        (install / "python").rename(runtime)
        requirements = stage / "requirements.txt"
        subprocess.run(
            [
                "uv",
                "export",
                "--project",
                str(ROOT / "backend"),
                "--locked",
                "--no-dev",
                "--no-emit-project",
                "--no-header",
                "--format",
                "requirements-txt",
                "-o",
                str(requirements),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        site = runtime / "lib/python3.13/site-packages"
        subprocess.run(
            [
                "uv",
                "pip",
                "install",
                "--target",
                str(site),
                "--python-version",
                PYTHON,
                "--python-platform",
                f"{machine}-manylinux_2_28",
                "--link-mode",
                "copy",
                "--only-binary",
                ":all:",
                "--require-hashes",
                "-r",
                str(requirements),
            ],
            check=True,
        )
        shutil.copytree(
            ROOT / "backend/src/prose_lab",
            site / "prose_lab",
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"),
        )
        shutil.copytree(
            frontend, install / "frontend", ignore=shutil.ignore_patterns(".DS_Store")
        )
        shutil.copyfile(
            ROOT / "scripts/portable/open_workspace.py", install / "open_workspace.py"
        )
        write_text(
            pkg / "usr/bin/arche-writer",
            '#!/bin/sh\nexec /opt/arche-writer/runtime/bin/python3 -I /opt/arche-writer/open_workspace.py "$@"\n',
            0o755,
        )
        # Keep existing terminal shortcuts and pinned desktop launchers working.
        (pkg / "usr/bin/text-rewrite").symlink_to("arche-writer")
        (pkg / "usr/bin/arche-writing").symlink_to("arche-writer")
        write_text(
            pkg / "usr/share/applications/text-rewrite.desktop",
            "[Desktop Entry]\nVersion=1.0\nType=Application\nName=arche-writer\n"
            "Comment=Check or rewrite a document in your browser\nExec=arche-writer\nIcon=arche-writer\n"
            "Terminal=true\nCategories=Office;Utility;\n",
        )
        icon = pkg / "usr/share/icons/hicolor/scalable/apps/arche-writer.svg"
        icon.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / "desktop/assets/icon.svg", icon)
        notices = pkg / "usr/share/doc/arche-writer/copyright"
        notices.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / "THIRD-PARTY-NOTICES.txt", notices)
        shutil.copyfile(ROOT / "LICENSE", notices.parent / "LICENSE")
        size_kib = (
            sum(
                file.stat().st_size
                for file in pkg.rglob("*")
                if file.is_file() and not file.is_symlink()
            )
            // 1024
        )
        write_text(
            pkg / "DEBIAN/control",
            f"Package: arche-writer\nVersion: {version}\nSection: editors\nPriority: optional\n"
            f"Architecture: {arch}\nMaintainer: arche-writer local builds <build@localhost.invalid>\n"
            f"Installed-Size: {size_kib}\nDepends: libc6 (>= 2.28), libstdc++6\nRecommends: xdg-utils\n"
            "Conflicts: arche-writing, text-rewrite\nReplaces: arche-writing, text-rewrite\n"
            "Provides: arche-writing, text-rewrite\n"
            "Description: arche-writer local editor for documents and optional Pangram checks\n"
            " Open arche-writer from your applications menu. Documents are stored locally.\n"
            " Hosted rewriting and optional scans use your own service accounts.\n",
        )
        output = f"arche-writer-{version}-Linux-{arch}.deb"
        args = [
            "dpkg-deb",
            "--root-owner-group",
            "-Zxz",
            "-z4",
            "--build",
            "pkg",
            output,
        ]
        if shutil.which("dpkg-deb"):
            subprocess.run(args, cwd=stage, check=True)
        else:
            # Only this staging directory is mounted. The builder cannot reach the network.
            subprocess.run(
                [
                    "docker",
                    "run",
                    "--rm",
                    "--network=none",
                    "--user",
                    f"{os.getuid()}:{os.getgid()}",
                    "-v",
                    f"{stage}:/work",
                    "-w",
                    "/work",
                    "ubuntu:22.04",
                    *args,
                ],
                check=True,
            )
        (stage / output).replace(output_dir / output)
        print(output_dir / output, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arch", choices=TARGETS)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    options = parser.parse_args()
    build(options.arch, options.output.resolve())
