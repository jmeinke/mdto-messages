# Releasing

Go resolves the repository-root module. An untagged revision can be installed with `go get github.com/jmeinke/mdto-messages@<commit>`. Go records the resulting pseudoversion in the consumer's go.mod. A future Go release uses a root SemVer tag.

For a registry release, synchronize the npm and Python version fields with the release notes, run the verification workflow on the release commit, and test each archive from a clean application. The source tree can be archived with `git archive HEAD`. npm and PyPI require separate trusted-publisher configuration for the repository, workflow file and GitHub environment before their first publication. Configure the environments with approval requirements. [npm trusted publishing](https://docs.npmjs.com/trusted-publishers/) · [PyPI trusted publishers](https://docs.pypi.org/trusted-publishers/)

The registry publishing workflow is manually dispatched for one registry and a matching immutable release tag. Review the artifacts and select the intended registry and version explicitly. The conversion library never receives credentials or communicates with messaging services.
