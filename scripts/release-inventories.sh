#!/usr/bin/env bash
set -euo pipefail

packages/python/.venv/bin/python scripts/inventory.py > "$RUNNER_TEMP/runtime-sbom.json"
npm sbom --package-lock-only --sbom-format=cyclonedx > "$RUNNER_TEMP/sbom.json"
for inventory in "$RUNNER_TEMP/runtime-sbom.json" "$RUNNER_TEMP/sbom.json"; do
  jq -e '.bomFormat == "CycloneDX" and (.components | type == "array" and length > 0)' "$inventory" > /dev/null
done
