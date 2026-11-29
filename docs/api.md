# API reference

| Operation | TypeScript | Go | Python |
|---|---|---|---|
| Render a draft | `convert(input, target, options?)` | `mdto.Convert(input, target)` | `convert(input, target, *, policy=…, max_input_length=…)` |
| Build message bodies | `toMessages(input, target, options?)` | `mdto.ToMessages(input, target)` | `to_messages(input, target, *, policy=…, max_input_length=…)` |
| Inspect the normalized document | `parseDocument(input, options?)` | `mdto.ParseDocument(input)` | `parse_document(input, *, policy=…, max_input_length=…)` |

Draft results contain text, a format identifier and structured diagnostics. HTML-capable targets also return an escaped fragment. Message batches contain ordered message bodies and diagnostics. Each diagnostic carries a stable code, a severity and an action description. The [catalog](../spec/diagnostics.json) lists supported codes. The [document schema](../spec/ir/v1.schema.json) describes version 1 of the public tree.

## Parameters

| Parameter | Accepted values | Scope |
|---|---|---|
| Markdown input | Unicode string | All operations |
| Draft target | plaintext, html, email, whatsapp, threema, signal, viber, google-chat, discord, telegram, teams, slack | convert |
| Message target | whatsapp, threema, viber, google-chat, discord, telegram, teams, slack | toMessages |
| Policy | readable (default), compact, strict | All operations |
| Input budget | 1–131072 UTF-16 units (default 32768) | All operations |

## Return values

| Operation | Fields | Example |
|---|---|---|
| convert | target, format, text, optional HTML fragment, diagnostics | [Multipart email](email.md) |
| toMessages | messages in send order, diagnostics | [Telegram entities](telegram.md), [Slack blocks](slack.md) |
| parseDocument | Version 1 normalized document and warning codes | [Document schema](../spec/ir/v1.schema.json) |

Go exposes the options through `ConvertWith(input, target, opts)`, `ToMessagesWith(input, target, opts)` and `ParseDocumentWith(input, opts)`. For example, `mdto.ConvertWith("**Ship**", mdto.WhatsApp, mdto.Options{Policy: mdto.Strict})` returns a draft and an error value.

## Options and errors

The readable policy preserves paragraph spacing. Compact reduces it. Strict rejects detected formatting losses. TypeScript uses `{ policy: "strict" }`, Python uses `policy="strict"`, and Go accepts an `mdto.Options` value through `ConvertWith`, `ToMessagesWith` and `ParseDocumentWith`. The maximum input length defaults to 32,768 UTF-16 units and can be set from 1 through 131,072. TypeScript uses `maxInputLength`, Python uses `max_input_length`, and Go uses `MaxInputLength`. Independent node, depth, table, intermediate-work and output limits still apply. Set a smaller budget for user-facing preview fields.

Blank API drafts return no messages and an EMPTY_MESSAGE diagnostic under the readable policy. Single-body targets return a limit error for oversized content. Telegram, Slack and Discord can return multiple bodies. Preserve their order. Supply recipients, authentication and transport outside the library.

| Failure | TypeScript or Python `ConversionError.code` | Go sentinel for `errors.Is` |
|---|---|---|
| Invalid input or options | `INVALID_INPUT` | `mdto.ErrInvalidInput` |
| Unknown destination | `UNKNOWN_TARGET` | `mdto.ErrUnknownTarget` |
| Conversion or message exceeds a limit | `LIMIT` | `mdto.ErrLimit` |
| Strict policy rejects formatting loss | `LOSS` | `mdto.ErrLoss` |

TypeScript infers the message body from the target literal. Go callers can inspect a concrete body with a type switch on `batch.Messages[i]`. Python's `to_messages` overloads expose the target's body type to type checkers. The catalog codes in a version 1 document's `warnings` field keep the serialized document independent of human-readable diagnostic wording. A reader can look up their severity and description in the catalog. Conversion results and message batches expose full `diagnostics` records.

## Known limitations

The shared fixtures define the common subset of the native parsers. They cover Unicode and link safety, lists, tables, footnotes, loss reporting, and splitting. Parsers may tokenize malformed Markdown differently. Strict mode covers recognized losses and does not guarantee exact formatting after delivery. Some composer styles depend on surrounding characters; for example, `2*3*4` is valid CommonMark emphasis. WhatsApp drafts preserve digit-delimited multiplication. Use a code span for literal expressions across all destinations.

The public document contains normalized output structure. Source positions, link titles, table alignment and original Markdown delimiters are not retained. Message boundaries preserve Unicode scalars; long grapheme clusters and URLs can cross a split. Confirm output in the app versions you support. [Target capabilities](platforms.md) · [Threat model](security/threat-model.md)
