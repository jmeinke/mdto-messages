# Changelog

This project follows Semantic Versioning. During 0.x, a minor version may change the public contract. Patch versions preserve public signatures. Where a supported interface is replaced, the release notes will name its replacement and the first version containing it.

## Unreleased

### Added

- Native TypeScript, Go and Python converters for chat drafts, email fragments and readable text.
- Structured message bodies for eight messaging APIs, including Telegram entities and Slack Block Kit.
- An offline parser, bounded conversion, configurable input length and structured diagnostics.

### Changed

- Slack preserves native blocks beside simplified blocks and across long replies. Strict mode rejects actual formatting losses. Human-readable drafts retain validated Latin-script hostnames and WhatsApp preserves digit-delimited multiplication.
- Go functions accept either the default call or the corresponding explicit options call: `ConvertWith`, `ToMessagesWith`, `ParseDocumentWith` and `buffer.DraftBuffer.FinishWith`.

- Go consumers of the early preview can migrate from `github.com/jmeinke/mdto-messages/packages/go` to the repository-root module `github.com/jmeinke/mdto-messages`. Use package `mdto`, pass the target as the second argument and call `ToMessages` for API content.
- Python uses `from mdto_messages import convert, to_messages`. TypeScript uses `import { convert, toMessages } from "mdto-messages"`. The target selects the output mode.
