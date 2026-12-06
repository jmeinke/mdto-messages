# Contributing

Include the Markdown input, destination, expected result and actual output when reporting a conversion bug. Use synthetic text. When behavior changes across implementations, add a case to the shared JSON corpus in `spec/` and test each affected language.

## Run the checks

From the repository root, use `npm ci --ignore-scripts && npm test`, `go test -race ./...` and `go vet ./...`. From `packages/python`, run `uv sync --frozen` followed by `uv run --frozen python -m unittest discover -s tests`. After building TypeScript and installing the Python project, run `packages/python/.venv/bin/python scripts/differential.py` from the root.

The [verification workflow](.github/workflows/check.yml) tests the compatibility floor on Linux, macOS and Windows with Node 20.19.0, Go 1.26.x and Python 3.10. Linux also runs Node 24, Go 1.27.x and Python 3.12, plus Python tests on 3.13 and 3.14. The pinned Go dependencies `golang.org/x/net` and `golang.org/x/text` both require Go 1.26.0. Check their declared minimums with `go list -m -json all` before changing the module floor.

When a dependency changes, review its license and lockfile hashes. CI generates both CycloneDX inventories from the installed dependencies and lockfiles. The [inventory script](scripts/release-inventories.sh) contains the generation commands.

## Commit messages

Use Conventional Commits with an English summary, such as `fix(go): preserve link targets` or `docs: clarify installation`. Use `feat` for new features and `fix` for bug fixes. A scope is optional. Mark breaking changes with `!` before the colon or a `BREAKING CHANGE:` footer.

Contributions use the project’s MIT license. For private vulnerability reports, see [SECURITY.md](SECURITY.md).

## Install the Python checkout

From the repository root, run `python -m pip install ./packages/python` in a virtual environment. To install a specific source revision directly, use `python -m pip install "mdto-messages @ git+https://github.com/jmeinke/mdto-messages.git@COMMIT#subdirectory=packages/python"` and replace COMMIT with its full Git hash.
