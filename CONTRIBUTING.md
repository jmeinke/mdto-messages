# Contributing

Include the Markdown input, destination, expected result and actual output when reporting a conversion bug. Use synthetic text. When behavior changes across implementations, add a case to the shared JSON corpus in `spec/` and test each affected language.

## Run the checks

From the repository root, use `npm ci --ignore-scripts && npm test`, `go test -race ./...` and `go vet ./...`. From `packages/python`, run `uv sync --frozen` followed by `uv run --frozen python -m unittest discover -s tests`. After building TypeScript and installing the Python project, run `packages/python/.venv/bin/python scripts/differential.py` from the root.

When a dependency changes, regenerate the runtime inventory with `packages/python/.venv/bin/python scripts/inventory.py` after syncing both lockfiles and the Go module. Review the component and license changes, then commit the updated inventory with the dependency update. For the npm inventory run `npm sbom --package-lock-only --sbom-format=cyclonedx > docs/security/sbom.json`.

## Commit messages

Use Conventional Commits with an English summary, such as `fix(go): preserve link targets` or `docs: clarify installation`. Use `feat` for new features and `fix` for bug fixes. A scope is optional. Mark breaking changes with `!` before the colon or a `BREAKING CHANGE:` footer.

Contributions use the project’s MIT license. For private vulnerability reports, see [SECURITY.md](SECURITY.md).
