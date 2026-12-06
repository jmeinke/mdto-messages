#!/usr/bin/env bash
# Verify the same archive that will be offered for download.
set -euo pipefail

out=${1:?expected the skill artifact directory}
install=$(mktemp -d)
trap 'rm -rf "$install"' EXIT
(cd "$out" && sha256sum --check *.zip.sha256)
unzip -q "$out"/*.zip -d "$install"
MDTO_SKILL_DIR="$install/mdto-messages" uv run --no-project --python 3.10 \
  python -I -m unittest discover -s tests/skill
