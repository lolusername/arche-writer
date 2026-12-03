"""Collect the four local installers and an offline device guide into one shareable ZIP."""

import argparse
import json
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile

ROOT = Path(__file__).resolve().parents[2]


def build(output: Path) -> Path:
    version = json.loads((ROOT / "desktop/package.json").read_text())["version"]
    prefix = f"Text-Rewrite-{version}"
    packages = [ROOT / "desktop/dist" / f"{prefix}-mac-arm64.zip"]
    portable = ROOT / "build/portable"
    packages += [portable / f"{prefix}-{platform}" for platform in ("windows-x64.zip", "Linux-amd64.deb", "Linux-arm64.deb")]
    for package in packages:
        if not package.is_file():
            raise FileNotFoundError(package)
    guide = Path(__file__).with_name("start_here.html").read_text(encoding="utf-8").replace("VERSION", version)
    output.mkdir(parents=True, exist_ok=True)
    destination = output / f"{prefix}-Sharing-Kit.zip"
    temporary = destination.with_suffix(".partial")
    try:
        with ZipFile(temporary, "w", compression=ZIP_STORED) as bundle:
            bundle.writestr("Start here.html", guide)
            for package in packages:
                bundle.write(package, f"Packages/{package.name}")
        with ZipFile(temporary) as bundle:
            if bad := bundle.testzip():
                raise ValueError(f"Archive verification failed for {bad}.")
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "build/portable")
    print(build(parser.parse_args().output))
