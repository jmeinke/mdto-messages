"""Verify runtime dependency pins and create a cross-language CycloneDX inventory.

Run with Python 3.11+ after npm ci and uv sync. Third-party component metadata
is local. The inventory uses package hashes from each ecosystem lock.
"""

from importlib import metadata
from pathlib import Path
import hashlib
import base64
import json
import subprocess
import tomllib
import sys

root = Path(__file__).resolve().parents[1]
reviewed_licenses = {
    "npm:marked": "MIT",
    "npm:marked-footnote": "MIT",
    "npm:entities": "BSD-2-Clause",
    "pypi:markdown-it-py": "MIT",
    "pypi:mdit-py-plugins": "MIT",
    "pypi:mdurl": "MIT",
    "pypi:idna": "BSD-3-Clause",
    "golang:golang.org/x/net": "BSD-3-Clause",
    "golang:golang.org/x/text": "BSD-3-Clause",
    "golang:github.com/yuin/goldmark": "MIT",
}
components = []


def record(eco, name, version, license_id, hashes):
    assert reviewed_licenses.get(f"{eco}:{name}") == license_id, (
        f"Review dependency or license change: {eco}/{name}"
    )
    components.append(
        dict(
            type="library",
            name=name,
            version=version,
            purl=f"pkg:{eco}/{name}@{version}",
            licenses=[{"license": {"id": license_id}}],
            hashes=hashes,
        )
    )


lock = json.loads((root / "package-lock.json").read_text(encoding="utf-8"))["packages"]
for key, data in lock.items():
    if not key or data.get("dev"):
        continue
    name = data.get("name") or key.rsplit("node_modules/", 1)[-1]
    pkg = json.loads((root / key / "package.json").read_text(encoding="utf-8"))
    assert pkg["version"] == data["version"], (
        f"Installed npm version differs from lock: {name}"
    )
    algo, digest = data["integrity"].split("-", 1)
    record(
        "npm",
        name,
        pkg["version"],
        pkg["license"],
        [
            {
                "alg": algo.upper().replace("SHA", "SHA-"),
                "content": base64.b64decode(digest).hex(),
            }
        ],
    )
pylock = tomllib.loads((root / "packages/python/uv.lock").read_text(encoding="utf-8"))
for pkg in pylock["package"]:
    if "registry" not in pkg["source"]:
        continue
    dist = metadata.metadata(pkg["name"])
    assert dist["Version"] == pkg["version"], (
        f"Installed Python version differs from lock: {pkg['name']}"
    )
    terms = [
        *(dist.get_all("Classifier") or []),
        dist.get("License", ""),
        dist.get("License-Expression", ""),
    ]
    license_id = reviewed_licenses[f"pypi:{pkg['name']}"]
    assert any(license_id in (term or "") for term in terms), (
        f"Unknown Python license: {pkg['name']}"
    )
    # Record every locked artifact digest alongside its distribution filename.
    artifacts = [pkg["sdist"], *pkg["wheels"]]
    record("pypi", pkg["name"], pkg["version"], license_id, [])
    components[-1]["properties"] = [
        {
            "name": "distribution-sha256:" + a["url"].rsplit("/", 1)[1],
            "value": a["hash"].split(":")[1],
        }
        for a in artifacts
    ]
gomod = root
paths = subprocess.check_output(
    [
        "go",
        "list",
        "-deps",
        "-f",
        "{{with .Module}}{{if not .Main}}{{.Path}}{{end}}{{end}}",
        ".",
    ],
    cwd=gomod,
    text=True,
)
modules = subprocess.check_output(
    ["go", "list", "-m", "-json", *sorted(set(paths.split()))], cwd=gomod, text=True
)
decoder = json.JSONDecoder()
while modules.strip():
    module, end = decoder.raw_decode(modules.lstrip())
    modules = modules.lstrip()[end:]
    if module.get("Main"):
        continue
    license_path = Path(module["Dir"]) / "LICENSE"
    license_id = reviewed_licenses["golang:" + module["Path"]]
    marker = (
        "Permission is hereby granted"
        if license_id == "MIT"
        else "Redistribution and use"
    )
    assert marker in license_path.read_text(encoding="utf-8")
    cached = json.loads(
        subprocess.check_output(
            [
                "go",
                "mod",
                "download",
                "-json",
                module["Path"] + "@" + module["Version"],
            ],
            cwd=gomod,
            text=True,
        )
    )
    record(
        "golang",
        module["Path"],
        module["Version"],
        license_id,
        [
            {
                "alg": "SHA-256",
                "content": hashlib.sha256(Path(cached["Zip"]).read_bytes()).hexdigest(),
            }
        ],
    )
    components[-1]["properties"] = [{"name": "go.sum", "value": cached["Sum"]}]
assert {c["purl"].split("@")[0] for c in components} == {
    "pkg:" + key.replace(":", "/", 1) for key in reviewed_licenses
}, "Review changes to the runtime dependency set"
document = {
    "bomFormat": "CycloneDX",
    "specVersion": "1.5",
    "version": 1,
    "components": components,
}
file = root / "docs/security/runtime-sbom.json"
if "--check" in sys.argv:
    assert document == json.loads(file.read_text(encoding="utf-8")), (
        "SBOM differs from installed metadata"
    )
else:
    file.write_text(json.dumps(document, indent=2) + "\n")
print(
    f"{len(components)} runtime components match dependency locks and reviewed licenses."
)
