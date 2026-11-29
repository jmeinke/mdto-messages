# Releasing

Go resolves the repository-root module. An untagged revision can be installed with `go get github.com/jmeinke/mdto-messages@<commit>`. Go records the resulting pseudoversion in the consumer's go.mod. Each Go release uses a root SemVer tag.

For a registry release, synchronize the npm and Python version fields with the release notes, run the verification workflow on the release commit, and test each archive from a clean application. Archive the exact release with `git archive --format=zip --prefix=mdto-messages/ --output=../mdto-source.zip vX.Y.Z`. npm and PyPI require separate trusted-publisher configuration for the repository, workflow file and GitHub environment before their first publication. Configure the environments with approval requirements. [npm trusted publishing](https://docs.npmjs.com/trusted-publishers/) · [PyPI trusted publishers](https://docs.pypi.org/trusted-publishers/)

The registry publishing workflow is manually dispatched for one registry and a matching immutable release tag. Review the artifacts and select the intended registry and version explicitly. The conversion library never receives credentials or communicates with messaging services.

## Release candidate

Use a tag such as `v0.1.0-rc.1` with npm version `0.1.0-rc.1` and Python version `0.1.0rc1`. Select the tag and one registry in the manual workflow. npm RC packages receive the `next` dist-tag. During the npm release build the registry-specific README replaces the checkout instructions in the archive.

Both GitHub environments require approval from `jmeinke` and accept deployment tags matching `v*`. Register the repository `jmeinke/mdto-messages`, workflow filename `publish.yml` and the matching environment (`npm` or `pypi`) in the respective registry account. PyPI accepts a pending publisher for a new project. A GitHub environment alone does not grant a registry publishing identity.

Before a stable tag, verify that the package names, registry READMEs and version badges resolve for the intended release, update the source README with the published versions, and install all three packages from fresh consumer projects.

## Maintainer checks

Before merging the release PR, verify the author email in GitHub's squash-merge form. For a CLI merge, explicitly supply `--author-email 941555+jmeinke@users.noreply.github.com`. Local Git identity applies to local commits. After merge, inspect the author/committer and compare the merged tree with the tested head before tagging. Keep published tags immutable.

The first npm upload used staged publishing. For subsequent releases, configure npm's GitHub Actions trusted publisher with owner `jmeinke`, repository `mdto-messages`, workflow `publish.yml` and environment `npm`. Verify that the workflow has permission for direct publication. Select the tagged commit when starting the workflow. After publication, verify npm's provenance link, PyPI's file attestations and a fresh Go install with default checksum verification. A signature alone does not identify the build workflow.

Create a draft GitHub Release from the published tag and the corresponding dated changelog section. From a clean checkout of that exact tag with Node 24 and Python 3.12, generate and attach the two CycloneDX files before publishing the release:

```sh
set -eu
test -z "$(git status --porcelain)"
tag=$(git describe --tags --exact-match HEAD)
assets=$(mktemp -d)
npm ci --ignore-scripts
uv sync --project packages/python --frozen --python 3.12
go mod download
packages/python/.venv/bin/python scripts/inventory.py > "$assets/runtime-sbom.json"
npm sbom --package-lock-only --sbom-format=cyclonedx > "$assets/sbom.json"
gh release upload "$tag" "$assets/runtime-sbom.json" "$assets/sbom.json"
```

Verify the three public installation examples before announcing the release.

Refresh the version-specific Slack notes in the guides and sync the website snapshot after publication.

After publication the npm job checks whether the registry lists provenance for the exact version. For independent cryptographic verification, install the public package in a fresh npm project and run `npm audit signatures`. A failed post-publication check requires investigation; the registry may already serve that version.
