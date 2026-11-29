# Runtime dependency decision

| Binding | Pinned production graph | Reason |
|---|---|---|
| TypeScript | marked 18.3.0, marked-footnote 1.4.0, entities 9.0.0 | Batch GFM tokens, numbered footnotes, full named/numeric character references. Each is directly declared; no additional runtime package. Marked satisfies the plugin peer requirement. |
| Go | Goldmark 1.8.7 | CommonMark, tables, task lists, strikethrough and footnotes in a single pure-Go module. |
| Python | markdown-it-py 4.3.0, mdit-py-plugins 0.6.1, mdurl 0.1.2 | Native parser and footnote tokens. The two direct dependencies reuse one parser; mdurl is transitive. |

Formatting, warnings, splitting, encoding and IR projection use these parsers and standard libraries. No additional bot SDK or application framework is required. With the sole-parser prototype, valid footnotes fell back to the whole source and entity text could change. The two additional TypeScript packages address those specific cases. Python wheels are pure Python. Go requires no CGO. All bindings have package-specific checksums. See [license inventory](../../THIRD_PARTY_NOTICES.md) and [SBOM](../security/runtime-sbom.json).

The exact lockfiles and installed metadata feed scripts/inventory.py. A changed, unknown or unreviewed runtime package fails the inventory check. Advisory policy uses npm audit, pip-audit and govulncheck. Re-run each at release. Parser replacement requires equivalent shared fixtures and comparative benchmarks.
