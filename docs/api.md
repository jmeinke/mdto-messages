# API reference

| Operation | TypeScript | Go | Python |
|---|---|---|---|
| Render a draft | `convert(input, target, options?)` | `mdto.Convert(input, target)` | `convert(input, target, **options)` |
| Build message bodies | `toMessages(input, target, options?)` | `mdto.ToMessages(input, target)` | `to_messages(input, target, *, policy=…, max_input_length=…)` |

Draft results contain text, a format identifier and structured diagnostics. HTML-capable targets also return an escaped fragment. Message batches contain ordered message bodies and diagnostics. Each diagnostic carries a stable code, a severity and an action description. The [catalog](../spec/diagnostics.json) lists supported codes.

## Parameters

| Parameter | Accepted values | Scope |
|---|---|---|
| Markdown input | Unicode string | All operations |
| Draft target | plaintext, html, email, whatsapp, threema, signal, viber, google-chat, discord, telegram, teams, slack | convert |
| Message target | whatsapp, threema, viber, google-chat, discord, telegram, teams, slack | toMessages |
| Policy | readable (default), compact, strict | All operations |
| Input budget | 1–131072 UTF-16 units (default 32768) | All operations |
| AI draft cleanup | `aiDraft` (Python `ai_draft`, Go `AIDraft`), default off | convert |
| Table layout | `tableMode` (Python `table_mode`, Go `TableMode`), default `auto` | convert |

Python also accepts a `language` keyword on `convert`. A German language tag selects “Tipp” for the rendered AI draft callout; the default tag is `en`.

## Return values

| Operation | Fields | Example |
|---|---|---|
| convert | target, format, text, optional HTML fragment, diagnostics | [Multipart email](email.md) |
| toMessages | messages in send order, diagnostics | [Telegram entities](telegram.md), [Slack blocks](slack.md) |

Go exposes the options through `ConvertWith(input, target, opts)` and `ToMessagesWith(input, target, opts)`. For example, `mdto.ConvertWith("**Ship**", mdto.WhatsApp, mdto.Options{Policy: mdto.Strict})` returns a draft and an error value.

## Options and errors

The readable policy preserves paragraph spacing. Compact reduces it. Strict rejects detected formatting losses. TypeScript uses `{ policy: "strict" }`, Python uses `policy="strict"`, and Go accepts an `mdto.Options` value through `ConvertWith` and `ToMessagesWith`. The input budget counts UTF-16 code units, even in Go and Python. For example, `😀` consumes two units. Use `maxInputLength` in TypeScript, `max_input_length` in Python or `MaxInputLength` in Go. Independent node, depth, table, intermediate-work and output limits still apply. Set a smaller budget for user-facing preview fields.

Blank API drafts return no messages and an EMPTY_MESSAGE diagnostic under the readable policy. Single-body targets return a limit error for oversized content. Telegram, Slack and Discord can return multiple bodies. Preserve their order. Supply recipients, authentication and transport outside the library.

| Failure | TypeScript or Python `ConversionError.code` | Go sentinel for `errors.Is` |
|---|---|---|
| Invalid input or options | `INVALID_INPUT` | `mdto.ErrInvalidInput` |
| Unknown destination | `UNKNOWN_TARGET` | `mdto.ErrUnknownTarget` |
| Conversion or message exceeds a limit | `LIMIT` | `mdto.ErrLimit` |
| Strict policy rejects formatting loss | `LOSS` | `mdto.ErrLoss` |

TypeScript infers the message body from the target literal. Go callers can inspect a concrete body with a type switch on `batch.Messages[i]`. Python's `to_messages` overloads expose the target's body type to type checkers. Conversion results and message batches expose full `diagnostics` records.

## AI-generated composer drafts

For Markdown pasted from an AI assistant, enable the draft profile explicitly. Existing calls keep the standard Markdown dialect and output. This option is intended for the composer conversion command.

| TypeScript | Python | Go |
| --- | --- | --- |
| `convert(markdown, "whatsapp", { aiDraft: true })` | `convert(markdown, "whatsapp", ai_draft=True)` | `mdto.ConvertWith(markdown, mdto.WhatsApp, mdto.Options{AIDraft: true})` |

The AI draft profile preserves digit multiplication and renders math in `$…$`, `$$…$$`, `\(…\)` and `\[…\]` as portable Unicode text. Code spans and code blocks stay literal. Numbered source markers use square brackets.

| Input inside a formula | Draft text |
| --- | --- |
| `\int_1^\infty \frac{1}{x^2} \, dx` | `∫[1, ∞] (1/x²) dx` |
| `\lim_{a \to \infty} \sqrt{1+\frac{1}{a}}` | `lim(a → ∞) √(1+(1/a))` |
| `\frac{a+b}{2x}` | `((a+b)/(2x))` |
| `\lfloor n/e \rfloor` | `⌊n/e⌋` |
| `\xrightarrow{n \to \infty}` | `—[n → ∞]→` |
| `\begin{pmatrix}a & b \\ c & d\end{pmatrix}` | `(a, b; c, d)` |

Common Greek letters, relations, set symbols, named functions, roots, fractions, binomials, short labels, sized brackets, scripts and decimal commas are supported. Scripts lacking Unicode equivalents use `^(…)` and `_(…)`. A standalone `aligned` environment separates equations with semicolons to keep rows distinct in HTML and text. Standalone rectangular `matrix`, `pmatrix` and `bmatrix` environments require cells without commas or semicolons.

This is a bounded text conversion. It does not evaluate expressions, expand macros, load packages or typeset TeX. Unknown commands, unsupported groups, ambiguous mixed numbers, more than 16 nested argument groups or more than 1,024 UTF-8 bytes keep a recognized span literal. Bare dollar amounts are preserved. A paired integer such as `$1$` can be recognized after a nearby equation and a mathematical phrase such as “Radius von” or “greater than”. Use `\(1\)` for unambiguous standalone numbers.

Recognized campaign parameters are removed from ordinary HTTP links. The converter keeps the complete query when it contains a signature-like key, a credential-like key or an ambiguous encoding. Other parameters retain their order and original encoding. Leave AI draft cleanup disabled to retain campaign parameters. Both profiles still validate link destinations and can normalize their presentation.

Use `tableMode` (`table_mode` in Python, `TableMode` in Go) to choose `auto`, `cards` or `code`. The default chooses the destination format, including native HTML tables for email. Text-only targets (WhatsApp, Google Chat, Telegram, Discord, Threema, Viber, Signal and plaintext) stack card fields on separate lines when AI draft mode is enabled or the caller explicitly requests cards. A fully bold textual first cell under a plain heading can replace its column label and serve as the row title. The remaining fields keep their labels. In AI drafts for these targets, unordered tasks use their checkbox as the bullet. Code renders the header and data rows line by line. An AI draft or an explicitly selected layout reports `hasTable` (`has_table`, `HasTable`) for parsed tables, so interfaces can offer the switch after conversion. A malformed pipe-separated paragraph remains ordinary Markdown text.

## Known limitations

The shared fixtures define the common subset of the native parsers. They cover Unicode and link safety, lists, tables, footnotes, loss reporting, and splitting. Parsers may tokenize malformed Markdown differently. Strict mode covers recognized losses and does not guarantee exact formatting after delivery. Some composer styles depend on surrounding characters; for example, `2*3*4` is valid CommonMark emphasis. WhatsApp drafts preserve digit-delimited multiplication. Use a code span for literal expressions across all destinations.

Message boundaries preserve Unicode scalars; long grapheme clusters and URLs can cross a split. Confirm output in the app versions you support. [Target capabilities](platforms.md) · [Threat model](security/threat-model.md)
