# Releasing

Go resolves the repository-root module. An untagged revision can be installed with `go get github.com/jmeinke/mdto-messages@<commit>`. Go records the resulting pseudoversion in the consumer's go.mod. Each Go release uses a root SemVer tag.

For a registry release, synchronize the npm and Python version fields with the release notes, run the verification workflow on the release commit, and test each archive from a clean application. Archive the exact release with `git archive --format=zip --prefix=mdto-messages/ --output=../mdto-source.zip vX.Y.Z`. npm and PyPI require separate trusted-publisher configuration for the repository, workflow file and GitHub environment before their first publication. Configure the environments with approval requirements. [npm trusted publishing](https://docs.npmjs.com/trusted-publishers/) · [PyPI trusted publishers](https://docs.pypi.org/trusted-publishers/)

The registry publishing workflow is manually dispatched for one registry and a matching immutable release tag. Review the artifacts and select the intended registry and version explicitly. The conversion library never receives credentials or communicates with messaging services.

## Stable release

1. Update the version fields, lockfiles and install examples. Date the changelog and link its version heading to the upcoming GitHub Release. From fresh consumer projects, test the local npm tarball, Python wheel and Go module checkout.
2. Wait for the release PR checks and squash-merge with the maintainer's GitHub noreply address. Check the merge author and verify that the tree on `main` matches the tested head.
3. Create the root version tag on the verified merge commit and push it. Go consumers can now install that tag. Create a draft GitHub Release for the tag using the dated changelog section.
4. Dispatch `publish.yml` at the tag for npm and for PyPI. Approve the corresponding GitHub environments. The npm dispatch first attaches the two CycloneDX inventories to the draft. If a post-publication check fails, check whether the registry already serves the version before retrying.
5. Install the exact published version in fresh npm, Python and Go projects and convert a sample message. Check npm provenance, PyPI file attestations and both GitHub Release assets. Publish the GitHub Release. Refresh any version-specific website guides.

## Release candidates

Use a tag such as `v0.2.0-rc.1` with npm version `0.2.0-rc.1` and Python version `0.2.0rc1`. Follow the same draft and dispatch sequence. npm release candidates receive the `next` dist-tag.

## Maintainer settings

The npm and PyPI trusted publishers use owner `jmeinke`, repository `mdto-messages`, workflow `publish.yml` and the matching GitHub environment. The first npm upload used staged publishing. Subsequent npm releases use direct trusted publication. After publication the npm job checks for registry provenance. To verify signatures independently, install the public package in a fresh npm project and run `npm audit signatures`.

For a CLI squash merge, supply `--author-email 941555+jmeinke@users.noreply.github.com`. Local Git identity applies only to local commits.
