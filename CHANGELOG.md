# Changelog

This project follows Semantic Versioning. During 0.x, a minor version may change the public contract. Patch versions preserve public signatures. Where a supported interface is replaced, the release notes will name its replacement and the first version containing it.

## [0.7.0](https://github.com/jmeinke/mdto-messages/releases/tag/v0.7.0) - 2026-12-24

- Render nested LaTeX in opt-in AI drafts across all text and rich destinations, including both offline skill editions. For example, `$\int_1^\infty \frac{1}{x^2} \, dx$` previously stayed literal and now becomes `∫[1, ∞] (1/x²) dx`.
- Support limits, roots, grouped fractions, common functions, scripts, Greek variants, sets, simple matrices and aligned equations. Use LaTeX glyphs for `\epsilon` (ϵ) and `\phi` (ϕ). Preserve unsupported formulas and ambiguous currency. Default conversion and message-body APIs are unchanged.
- Update the Go IDNA dependency to golang.org/x/net v0.64.0 for [GO-2026-7051](https://pkg.go.dev/vuln/GO-2026-7051).

## [0.6.1](https://github.com/jmeinke/mdto-messages/releases/tag/v0.6.1) - 2026-12-06

- List all nine messenger draft targets in the npm and PyPI descriptions and include Google Chat in the PyPI keywords.
- Add tested WhatsApp and Google Chat examples and clarify draft and API support, IDE documentation and runtime compatibility.

## [0.6.0](https://github.com/jmeinke/mdto-messages/releases/tag/v0.6.0) - 2026-12-06

- Package the offline messenger skill for nine destinations. Choose the standard or no-attribution edition and install the ZIP in a supported assistant host.
- Add Claude and OpenAI plugin packages for directory distribution. Store publication is separate from the release downloads.
- Preserve spacing around callout content and render the German tip label as “Tipp” for German skill drafts.
- Ensure UTF-16 chunk splitting makes forward progress and cover the boundary case with a regression test.

## [0.5.0](https://github.com/jmeinke/mdto-messages/releases/tag/v0.5.0) - 2026-12-05

- AI drafts render more mathematical notation in plain text, including decimal commas, floor brackets and the bounded sum in the 37% stopping-rule example.
- Text-only draft targets stack table fields on separate lines in AI draft mode or explicit cards mode. A bold textual first cell can serve as the card title. Unordered tasks in text-only AI drafts use the checkbox as their bullet. Default conversion and rich targets retain their existing layouts.

## [0.4.0](https://github.com/jmeinke/mdto-messages/releases/tag/v0.4.0) - 2026-12-05

- Opt into AI draft rendering in TypeScript, Python and Go to convert simple formulas to Unicode, preserve code, and make assistant citations and ordinary tracking links easier to read. The default conversion profile is unchanged. Message-body APIs reject draft-only options.
- Choose automatic table layout, labeled cards or code blocks for composer drafts. Enhanced conversion results indicate whether a table was found. Go users constructing Options or Result with positional struct literals should switch to keyed fields.
- Open the matching browser converter from the platform examples and package documentation.

## [0.3.1](https://github.com/jmeinke/mdto-messages/releases/tag/v0.3.1) - 2026-11-30

- Correct WhatsApp and Google Chat link text in both drafts and API bodies. For example, `**[guide](https://y.org)**` becomes `*guide:* https://y.org`, and `(see [faq](https://z.org))` becomes `(see faq: https://z.org)`. Consumers comparing exact output should update their snapshots.
- A plain host label such as `[x.org](https://x.org/path?q=1)` becomes `https://x.org/path?q=1`. Ambiguous continuations such as `.com` and `/more` stay separated from the destination.
- Extend the offline browser playground with Telegram and Slack API bodies and diagnostics. Document draft feature support and streaming input, and add Python 3.13/3.14 CI and cross-language Unicode coverage.

## [0.3.0](https://github.com/jmeinke/mdto-messages/releases/tag/v0.3.0) - 2026-11-29

### Changed

**Breaking output change for WhatsApp and Google Chat.** Call signatures stay the same. Consumers that compare draft strings or API body text need to update their expected values.

- WhatsApp and Google Chat render each table row as one bullet, for example `- Plan: Pro · Price: 12`. Every field retains its header. Empty values display as an em dash.
- In those two targets, named HTTP(S) links and linked image descriptions render as `Label: URL`. A space separates the rendered URL from immediately following text or a closing formatting marker. The existing link validation and international hostname rules apply.
- The same text changes appear in WhatsApp Cloud and Google Chat message bodies. Update snapshots and check near-limit messages against the new text length. Strict mode continues to report table formatting loss.

### Fixed

- Python now handles an underscore inside an angle-bracket autolink such as `<https://example.org/a_b>` without reporting `AMBIGUOUS_MARKER`, matching Go and TypeScript.

## [0.2.0](https://github.com/jmeinke/mdto-messages/releases/tag/v0.2.0) - 2026-11-29

### Changed

- Slack message bodies gain required `text` and `mrkdwn: false` fields. Each part gets its own notification and screen-reader fallback. Use keyed Go struct literals and update mocks that construct Slack bodies. To supply your own summary, set `text` **after** spreading the generated body.

- Slack fills the remaining space after short blocks before splitting a long paragraph, reducing the number of notifications.

### Removed

- The streaming draft buffer has been removed in all three languages. Bound incoming chunks in the caller, decode UTF-8 across chunk boundaries if needed, then pass the complete string to the draft or message converter.
- The normalized document parser and its tree types are now internal. Use `convert` for rendered drafts or `toMessages` (Python `to_messages`, Go `ToMessages`) for delivery payloads. Applications that need a syntax tree should use a Markdown parser directly.

## [0.1.0](https://github.com/jmeinke/mdto-messages/releases/tag/v0.1.0) - 2026-11-29

### Added

- Native TypeScript, Go and Python converters for chat drafts, email fragments and readable text.
- Structured message bodies for eight messaging APIs, including Telegram entities and Slack Block Kit.
- An offline parser, bounded conversion, configurable input length and structured diagnostics.

- Slack preserves native blocks beside simplified blocks and across long replies. Strict mode rejects actual formatting losses. Human-readable drafts retain validated Latin-script hostnames and WhatsApp preserves digit-delimited multiplication.
- Go functions accept either the default call or the corresponding explicit options call: `ConvertWith`, `ToMessagesWith`, `ParseDocumentWith` and `buffer.DraftBuffer.FinishWith`.

Python exposes `convert` and `to_messages`; TypeScript exposes `convert` and `toMessages`. Early Go preview users can migrate to the root module `github.com/jmeinke/mdto-messages` and pass the target as the second argument to `Convert` or `ToMessages`.
