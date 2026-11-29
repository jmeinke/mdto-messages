# Match the registry statement to the tarball and GitHub Actions build just published.
any(.attestations[] | select(.predicateType == "https://slsa.dev/provenance/v1")
    | .bundle.dsseEnvelope.payload | @base64d | fromjson;
    any(.subject[]; .name == $package and .digest.sha512 == $sha512)
    and (.predicate.buildDefinition |
      .externalParameters.workflow == {repository: $repo, ref: $ref, path: ".github/workflows/publish.yml"}
      and any(.resolvedDependencies[];
              .uri == ("git+" + $repo + "@" + $ref) and .digest.gitCommit == $commit)))
