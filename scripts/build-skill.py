"""Build the portable Agent Skill ZIP from the library and its locked runtime."""

import argparse
import hashlib
import json
import subprocess
import tomllib
import zipfile
from email.parser import Parser
from importlib.metadata import distribution
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/mdto-messages"
PYTHON = ROOT / "packages/python"
VENDOR = Path("scripts/vendor")


def archive_files():
    files = {Path("LICENSE"): ROOT / "LICENSE", Path("SKILL.md"): SKILL / "SKILL.md"}
    for name in ("agents/openai.yaml", "assets/icon.png"):
        files[Path(name)] = SKILL / name
    for path in (SKILL / "scripts").glob("*.py"):
        files[path.relative_to(SKILL)] = path
    for path in (PYTHON / "src/mdto_messages").rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts:
            files[VENDOR / path.relative_to(PYTHON / "src")] = path

    lock = subprocess.check_output(
        [
            "uv",
            "export",
            "--project",
            str(PYTHON),
            "--locked",
            "--format",
            "pylock.toml",
            "--no-emit-project",
            "--no-default-groups",
        ],
        text=True,
    )
    for package in tomllib.loads(lock)["packages"]:
        dist = distribution(package["name"])
        if dist.version != package["version"] or not dist.files:
            raise ValueError(f"Install the locked distribution for {dist.name}")
        wheel = Parser().parsestr(dist.read_text("WHEEL") or "")
        tags = wheel.get_all("Tag", [])
        if (
            wheel.get("Root-Is-Purelib", "").lower() != "true"
            or "py3-none-any" not in tags
            or any(not tag.endswith("-none-any") for tag in tags)
        ):
            raise ValueError(
                f"{dist.name} needs a universal Python 3 wheel for the skill"
            )
        for path in dist.files:
            if path.is_absolute() or ".." in path.parts or "__pycache__" in path.parts:
                continue  # Environment-specific launchers and bytecode.
            if path.parts[0].endswith(".dist-info") and path.name in {
                "INSTALLER",
                "RECORD",
                "REQUESTED",
                "direct_url.json",
                "uv_cache.json",
            }:
                continue
            files[VENDOR / path] = Path(path.locate())
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outdir", type=Path)
    args = parser.parse_args()
    version = json.loads((ROOT / "package.json").read_text())["version"]
    args.outdir.mkdir(parents=True, exist_ok=True)
    files = {path: source.read_bytes() for path, source in archive_files().items()}
    setting = Path("scripts/attribution-default.json")
    for suffix, default in (("", (SKILL / setting).read_bytes()), ("-no-attribution", b"false\n")):
        files[setting] = default
        artifact = args.outdir / f"mdto-messages-skill{suffix}-v{version}.zip"
        with zipfile.ZipFile(artifact, "w") as archive:
            for name, content in sorted(files.items()):
                # Fixed metadata and stored bytes make checksums independent of OS, zlib and mtime.
                info = zipfile.ZipInfo(f"mdto-messages/{name.as_posix()}")
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                archive.writestr(info, content)
        digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
        artifact.with_suffix(".zip.sha256").write_text(
            f"{digest}  {artifact.name}\n", encoding="ascii"
        )
        print(artifact)


if __name__ == "__main__":
    main()
