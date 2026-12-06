# Releasing

Go resolves the repository-root module. An untagged revision can be installed with `go get github.com/jmeinke/mdto-messages@<commit>`. Go records the resulting pseudoversion in the consumer's go.mod. Each Go release uses a root SemVer tag.

Registry releases use a matching immutable tag and one manual workflow dispatch per registry. Before the first release, configure trusted publishing for the repository, workflow and approval environment in both registries. [npm trusted publishing](https://docs.npmjs.com/trusted-publishers/) · [PyPI trusted publishers](https://docs.pypi.org/trusted-publishers/)

## Output compatibility before 1.0

Group intended changes to existing draft formatting or API output in a minor release. A patch can correct behavior against the documented contract. For either, record the affected targets and a representative input and output in the changelog when consumers can observe the difference. Update the shared [draft fixtures](../spec/conformance.json) or [message fixtures](../spec/messages.json) alongside the code so all three implementations agree on the changed cases.

Before declaring 1.0, document which public signatures, payload shapes, diagnostics and rendering rules consumers can rely on, and record receiving-app checks in the [platform guide](platforms.md). Its dated observations distinguish behavior seen in actual clients from output verified by the fixture suites.

## Stable release

1. Update the version fields and lockfiles. Date the changelog and link its version heading to the upcoming GitHub Release. From fresh consumer projects, test the local npm tarball, Python wheel and Go module checkout.
2. Wait for the release PR checks and squash-merge with the maintainer's GitHub noreply address. Check the merge author and verify that the tree on `main` matches the tested head.
3. Create the root version tag on the verified merge commit and push it. Go consumers can now install that tag. Create a draft GitHub Release for the tag using the dated changelog section.
4. Dispatch `publish.yml` at the tag for npm and for PyPI. Approve the corresponding GitHub environments. The npm dispatch first attaches the two CycloneDX inventories, both standalone skill ZIPs, the four directory plugin ZIPs and the matching ZIP checksum files to the draft. If a post-publication check fails, check whether the registry already serves the version before retrying.
5. Install the exact published version in fresh npm, Python and Go projects and convert a sample message. Check npm provenance, PyPI file attestations and the assets on the draft GitHub Release. Download both skill editions and their matching checksums, verify the digests, and run a draft from each extracted ZIP before publishing. Verify the four plugin packages using the [directory release guide](plugin-directories.md#reproduce-the-packages). Publish the GitHub Release. Refresh any version-specific website guides.

After a target or package description changes, compare the live npm and PyPI summaries and keywords with the release manifests. Check the GitHub repository’s About description separately in repository settings. Socket displays metadata from the published npm package and can refresh later.

## Release candidates

Use a tag such as `v0.2.0-rc.1` with npm version `0.2.0-rc.1` and Python version `0.2.0rc1`. Follow the same draft and dispatch sequence. npm release candidates receive the `next` dist-tag.

## Maintainer settings

The npm and PyPI trusted publishers use owner `jmeinke`, repository `mdto-messages`, workflow `publish.yml` and the matching GitHub environment. The first npm upload used staged publishing. Subsequent npm releases use direct trusted publication. After publication the npm job checks for registry provenance. To verify signatures independently, install the public package in a fresh npm project and run `npm audit signatures`.

For a CLI squash merge, supply `--author-email 941555+jmeinke@users.noreply.github.com`. Local Git identity applies only to local commits.

## Build the skill artifacts locally

From the repository root, build both editions into an empty directory outside the package build output. The verifier checks the archive checksums and exercises the extracted skills.

```sh
out=$(mktemp -d)
uv run --project packages/python --locked --python 3.12 python scripts/build-skill.py "$out"
bash scripts/verify-skill.sh "$out"
```
