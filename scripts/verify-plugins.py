"""Verify the directory archives and exercise each extracted skill in isolation."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import struct
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = "skills/mdto-messages/"


def verify_package(package, platform, version, skill, attribution):
    checksum = hashlib.sha256(package.read_bytes()).hexdigest()
    if package.with_suffix(".zip.sha256").read_text().split() != [checksum, package.name]:
        raise ValueError(f"Incorrect checksum for {package.name}")
    manifest_path = ".claude-plugin/plugin.json" if platform == "claude" else "plugin.json"
    with zipfile.ZipFile(package) as archive, tempfile.TemporaryDirectory() as working:
        manifest = json.loads(archive.read(manifest_path))
        if (manifest["name"], manifest["version"]) != ("mdto-messages", version):
            raise ValueError(f"Incorrect {platform} plugin identity")
        expected = {manifest_path, "LICENSE"} | set(skill)
        if platform == "claude":
            expected.add("README.md")
            listing = manifest
            listing_fields = ("name", "description", "privacyPolicyUrl", "supportUrl", "documentationUrl")
            icons = [manifest["icon"]]
        else:
            interface = manifest["extensions"]["com.openai"]["interface"]
            listing = interface
            listing_fields = ("displayName", "shortDescription", "longDescription", "developerName",
                              "category", "privacyPolicyURL", "supportURL")
            icons = [interface["composerIcon"], interface["logo"]]
            icons += [interface[key] for key in ("composerIconDark", "logoDark") if key in interface]
        for field in listing_fields:
            if not isinstance(listing.get(field), str) or not listing[field].strip():
                raise ValueError(f"Missing {platform} listing field: {field}")
        for icon in icons:
            asset = icon.removeprefix("./")
            if not asset.startswith("assets/"):
                raise ValueError(f"Invalid listing asset path: {icon}")
            data = archive.read(asset)
            if data != skill[SKILL_ROOT + "assets/icon.png"]:
                raise ValueError(f"Listing icon differs from the bundled skill icon: {icon}")
            if data[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR":
                raise ValueError(f"Invalid PNG header for {asset}")
            width, height = struct.unpack(">II", data[16:24])
            if width != height or not 48 <= width <= 4096 or len(data) > 5 * 1024**2:
                raise ValueError(f"Unsupported listing image dimensions or size: {asset}")
            expected.add(asset)
        names = archive.namelist()
        if len(set(names)) != len(names) or set(names) != expected:
            raise ValueError(f"Missing, duplicate or unexpected files in {package}")
        for entry in archive.infolist():
            name = PurePosixPath(entry.filename)
            if (name.is_absolute() or ".." in name.parts or name.as_posix() != entry.filename
                    or "\\" in entry.filename or ":" in entry.filename
                    or stat.S_IFMT(entry.external_attr >> 16) != stat.S_IFREG):
                raise ValueError(f"Unsafe plugin member: {entry.filename}")
        for name, body in skill.items():
            if archive.read(name) != body:
                raise ValueError(f"Packaged skill differs from the portable ZIP: {name}")
        if archive.read("LICENSE") != skill[SKILL_ROOT + "LICENSE"]:
            raise ValueError("Missing or incorrect plugin license")
        archive.extractall(working)
        # Each archive is installed in its own empty directory; the suite starts
        # the bundled converter with -I -S, so project dependencies cannot leak in.
        subprocess.run(
            [sys.executable, "-I", "-m", "unittest", "discover", "-s", str(ROOT / "tests/skill")],
            cwd=working, check=True,
            env={**os.environ, "MDTO_SKILL_DIR": str(Path(working) / SKILL_ROOT),
                 "MDTO_SKILL_EXPECT_ATTRIBUTION": "1" if attribution else "0"},
        )
        print(f"Verified {package.name}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skill_dir", type=Path)
    parser.add_argument("outdir", type=Path)
    args = parser.parse_args()
    version = json.loads((ROOT / "package.json").read_text())["version"]
    for variant in ("", "-no-attribution"):
        with zipfile.ZipFile(args.skill_dir / f"mdto-messages-skill{variant}-v{version}.zip") as archive:
            skill = {"skills/" + name: archive.read(name) for name in archive.namelist()}
        for platform in ("claude", "openai"):
            package = args.outdir / f"mdto-messages-{platform}-plugin{variant}-v{version}.zip"
            verify_package(package, platform, version, skill, attribution=not variant)


if __name__ == "__main__":
    main()
