"""Collect the four local installers and an offline device guide into one shareable ZIP."""

import argparse
import json
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile

ROOT = Path(__file__).resolve().parents[2]


def build(output: Path, mac_dmg: Path | None) -> Path:
    version = json.loads((ROOT / "desktop/package.json").read_text())["version"]
    prefix = f"arche-writer-{version}"
    mac_name = f"{prefix}-mac-arm64.dmg"
    packages = [mac_dmg or ROOT / "desktop/dist" / mac_name]
    packages += [output / f"{prefix}-{platform}" for platform in ("windows-x64.zip", "Linux-amd64.deb", "Linux-arm64.deb")]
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
            bundle.write(ROOT / "LICENSE", "LICENSE")
            bundle.write(ROOT / "THIRD-PARTY-NOTICES.txt", "THIRD-PARTY-NOTICES.txt")
            for package in packages:
                name = mac_name if package == packages[0] else package.name
                bundle.write(package, f"Packages/{name}")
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
    parser.add_argument("--mac-dmg", type=Path, help="Path to the Mac disk image.")
    options = parser.parse_args()
    print(build(options.output, options.mac_dmg))
