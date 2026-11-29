# Third-party notices

The original library code is MIT-licensed. Runtime packages are consumed as dependencies. Their original terms and component notices apply when bundling or redistributing them. Complete license texts are in [docs/licenses](docs/licenses/). Libraries examined during research supplied no copied source code.

| Component | License | Purpose |
|---|---|---|
| marked | MIT; additional component notices in its LICENSE | TypeScript GFM lexer |
| marked-footnote | MIT | Reference and definition tokens |
| entities | BSD-2-Clause | Context-appropriate character-reference decoding |
| idna | BSD-3-Clause | UTS #46 internationalized hostnames in Python |
| golang.org/x/net, golang.org/x/text | BSD-3-Clause | Internationalized hostnames and Unicode processing in Go |
| Goldmark | MIT | Go parser and native GFM extensions |
| markdown-it-py | MIT, including upstream markdown-it notice | Python CommonMark parser |
| mdit-py-plugins | MIT | Footnote extension |
| mdurl | MIT | URL handling used by markdown-it-py |

For exact runtime versions and distribution hashes, see the lockfiles and the cross-language SBOM. Go module checksums are in go.sum. The runtime SBOM lists dependencies across all three languages. The separate npm SBOM includes development tooling. TypeScript and the example bundler esbuild are development dependencies. Starting with 0.2.0, both inventories are attached to each [GitHub release](https://github.com/jmeinke/mdto-messages/releases).
