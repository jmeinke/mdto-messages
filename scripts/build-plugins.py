"""Package the verified portable skill for the Claude and OpenAI directories."""

import argparse
import hashlib
import json
import stat
import zipfile
from pathlib import Path, PurePosixPath

from distribution_archive import write_archive

ROOT = Path(__file__).resolve().parents[1]
MANIFESTS = {"claude": ".claude-plugin/plugin.json", "openai": "plugin.json"}


def read_skill(path):
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    if path.with_suffix(".zip.sha256").read_text().split() != [checksum, path.name]:
        raise ValueError(f"Incorrect skill checksum for {path.name}")
    files = {}
    with zipfile.ZipFile(path) as archive:
        for entry in archive.infolist():
            name = PurePosixPath(entry.filename)
            mode = stat.S_IFMT(entry.external_attr >> 16)
            if (not entry.filename.startswith("mdto-messages/") or name.as_posix() != entry.filename
                    or ".." in name.parts or "\\" in entry.filename or ":" in entry.filename
                    or mode not in (0, stat.S_IFREG)):
                raise ValueError(f"Invalid skill file: {entry.filename}")
            dest = f"skills/{name}"
            if dest in files:
                raise ValueError(f"Duplicate skill file: {entry.filename}")
            files[dest] = archive.read(entry)
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skill_dir", type=Path)
    parser.add_argument("outdir", type=Path)
    args = parser.parse_args()
    version = json.loads((ROOT / "package.json").read_text())["version"]
    args.outdir.mkdir(parents=True, exist_ok=True)
    for variant in ("", "-no-attribution"):
        skill = read_skill(args.skill_dir / f"mdto-messages-skill{variant}-v{version}.zip")
        package_plugins(skill, args.outdir, variant, version)


def package_plugins(skill, outdir, variant, version):
    for platform, manifest_path in MANIFESTS.items():
        template = ROOT / "plugins" / platform
        files = {
            **skill,
            "LICENSE": skill["skills/mdto-messages/LICENSE"],
            "assets/icon.png": (ROOT / "plugins/assets/icon.png").read_bytes(),
        }
        # Ship just the manifest, plugin readme and checked-in listing assets.
        manifest = json.loads((template / manifest_path).read_text(encoding="utf-8"))
        manifest["version"] = version
        files[manifest_path] = (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode()
        readme = template / "README.md"
        if readme.exists():
            files["README.md"] = readme.read_bytes()
        package = outdir / f"mdto-messages-{platform}-plugin{variant}-v{version}.zip"
        write_archive(package, sorted(files.items()))
        print(package)


if __name__ == "__main__":
    main()
