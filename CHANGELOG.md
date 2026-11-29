# Changelog

This project follows Semantic Versioning. During 0.x, a minor version may change the public contract. Patch versions preserve public signatures. Where a supported interface is replaced, the release notes will name its replacement and the first version containing it.

## Unreleased (planned 0.2.0)

### Changed

- Slack message bodies gain required `text` and `mrkdwn: false` fields. Each part gets its own notification and screen-reader fallback. Use keyed Go struct literals and update mocks that construct Slack bodies. To supply your own summary, set `text` **after** spreading the generated body.

## [0.1.0](https://github.com/jmeinke/mdto-messages/releases/tag/v0.1.0) - 2026-11-29

### Added

- Native TypeScript, Go and Python converters for chat drafts, email fragments and readable text.
- Structured message bodies for eight messaging APIs, including Telegram entities and Slack Block Kit.
- An offline parser, bounded conversion, configurable input length and structured diagnostics.

- Slack preserves native blocks beside simplified blocks and across long replies. Strict mode rejects actual formatting losses. Human-readable drafts retain validated Latin-script hostnames and WhatsApp preserves digit-delimited multiplication.
- Go functions accept either the default call or the corresponding explicit options call: `ConvertWith`, `ToMessagesWith`, `ParseDocumentWith` and `buffer.DraftBuffer.FinishWith`.

Python exposes `convert` and `to_messages`; TypeScript exposes `convert` and `toMessages`. Early Go preview users can migrate to the root module `github.com/jmeinke/mdto-messages` and pass the target as the second argument to `Convert` or `ToMessages`.
