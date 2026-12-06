"""Package the verified portable skill for the Claude and OpenAI directories."""

import argparse
import hashlib
import json
import stat
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
MANIFESTS = {"claude": ".claude-plugin/plugin.json", "openai": "plugin.json"}


def read_skill(path, version):
    if path.name != f"mdto-messages-skill-v{version}.zip":
        raise ValueError("Skill archive filename must match the package version")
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


def write_package(path, files):
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in sorted(files.items()):
            # Fixed Unix permissions and timestamp match the reproducible portable ZIP.
            entry = zipfile.ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    path.with_suffix(".zip.sha256").write_text(f"{digest}  {path.name}\n", encoding="ascii")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("skill_zip", type=Path)
    parser.add_argument("outdir", type=Path)
    args = parser.parse_args()
    version = json.loads((ROOT / "package.json").read_text())["version"]
    skill = read_skill(args.skill_zip, version)
    args.outdir.mkdir(parents=True, exist_ok=True)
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
        package = args.outdir / f"mdto-messages-{platform}-plugin-v{version}.zip"
        write_package(package, files)
        print(package)


if __name__ == "__main__":
    main()
