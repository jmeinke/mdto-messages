# Releasing

Go resolves the repository-root module. An untagged revision can be installed with `go get github.com/jmeinke/mdto-messages@<commit>`. Go records the resulting pseudoversion in the consumer's go.mod. A future Go release uses a root SemVer tag.

For a registry release, synchronize the npm and Python version fields with the release notes, run the verification workflow on the release commit, and test each archive from a clean application. The source tree can be archived with `git archive HEAD`. npm and PyPI require separate trusted-publisher configuration for the repository, workflow file and GitHub environment before their first publication. Configure the environments with approval requirements. [npm trusted publishing](https://docs.npmjs.com/trusted-publishers/) · [PyPI trusted publishers](https://docs.pypi.org/trusted-publishers/)

The registry publishing workflow is manually dispatched for one registry and a matching immutable release tag. Review the artifacts and select the intended registry and version explicitly. The conversion library never receives credentials or communicates with messaging services.

## Release candidate

Use a tag such as `v0.1.0-rc.1` with npm version `0.1.0-rc.1` and Python version `0.1.0rc1`. Select the tag and one registry in the manual workflow. npm RC packages receive the `next` dist-tag. During the npm release build the registry-specific README replaces the checkout instructions in the archive.

Both GitHub environments require approval from `jmeinke` and accept deployment tags matching `v*`. Register the repository `jmeinke/mdto-messages`, workflow filename `publish.yml` and the matching environment (`npm` or `pypi`) in the respective registry account. PyPI accepts a pending publisher for a new project. A GitHub environment alone does not grant a registry publishing identity.

Before a stable tag, verify that the package names, registry READMEs and version badges resolve for the intended release, update the source README with the published versions, and install all three packages from fresh consumer projects.
