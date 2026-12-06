#!/usr/bin/env bash
# Verify the same archive that will be offered for download.
set -euo pipefail

out=${1:?expected the skill artifact directory}
install=$(mktemp -d)
trap 'rm -rf "$install"' EXIT
(cd "$out" && sha256sum --check *.zip.sha256)
for edition in standard no-attribution; do
  case "$edition" in
    standard) archives=("$out"/mdto-messages-skill-v*.zip); expected=1 ;;
    no-attribution) archives=("$out"/mdto-messages-skill-no-attribution-v*.zip); expected=0 ;;
  esac
  test "${#archives[@]}" -eq 1
  unzip -q "${archives[0]}" -d "$install/$edition"
  cmp skills/mdto-messages/assets/icon.png "$install/$edition/mdto-messages/assets/icon.png"
  cmp skills/mdto-messages/agents/openai.yaml "$install/$edition/mdto-messages/agents/openai.yaml"
  MDTO_SKILL_EXPECT_ATTRIBUTION="$expected" MDTO_SKILL_DIR="$install/$edition/mdto-messages" \
    uv run --no-project --python 3.10 python -I -m unittest discover -s tests/skill
done
