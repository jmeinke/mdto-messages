"""Check the registry listings against the library's public draft targets."""

import json
import runpy
import tomllib
from pathlib import Path
from typing import get_args

npm = json.loads(Path("package.json").read_text())
python = tomllib.loads(Path("packages/python/pyproject.toml").read_text())["project"]

if npm["version"].replace("-rc.", "rc") != python["version"]:
    raise SystemExit(f"Package versions differ: npm {npm['version']}, Python {python['version']}")
if npm["description"] != python["description"]:
    raise SystemExit("npm and PyPI descriptions differ")

# Load only the public type definitions. CI checks metadata before installing packages.
types = runpy.run_path("packages/python/src/mdto_messages/types.py")
for target in get_args(types["Target"]):
    if target in {"html", "email", "plaintext"}:
        continue
    keyword = "microsoft-teams" if target == "teams" else target
    name = keyword.replace("-", " ")
    if name not in npm["description"].casefold():
        raise SystemExit(f"Registry description omits {name}")
    for registry, metadata in (("npm", npm), ("PyPI", python)):
        if keyword not in metadata["keywords"]:
            raise SystemExit(f"{registry} keywords omit {keyword}")
