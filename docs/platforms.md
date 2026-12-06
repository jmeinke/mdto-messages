# Draft and API support by platform

The common fixtures check exact output and diagnostic codes. The message-body corpus checks payload structure locally. A receiving application's version, editor settings and fonts can affect rendering.

| Destination | Behavior and scope | Evidence |
|---|---|---|
| WhatsApp | Single-star bold, underscore italics, tilde strike, code and quote markers. Headings become emphasis. | [Formatting](https://faq.whatsapp.com/539178204879377) |
| Telegram composer | Double-star bold, double-underscore italics, doubled tildes. Text prepared for manual paste. Individual mobile composers may leave markers visible. | Composer observation; client-dependent. The Bot API contract applies to the row below. |
| Telegram Bot API | sendMessage content with entities. UTF-16 offsets, no parse_mode. Nested code suppresses overlapping styling with a warning. Conservative 4096 UTF-16 units per body. | [MessageEntity](https://core.telegram.org/bots/api#messageentity), [sendMessage](https://core.telegram.org/bots/api#sendmessage) |
| Slack | Paste uses rich HTML. API uses rich text sections and native lists, quotes and preformatted blocks for supported shapes. Each body contains one rich-text block. Lists, quotes and code keep their native structure beside tables or horizontal rules. Bodies split between elements at a local 3,000 UTF-16-unit budget. The first piece of an oversized paragraph can share a body with preceding elements, and its last piece can share a body with the next block. | [Rich text blocks](https://docs.slack.dev/reference/block-kit/blocks/rich-text-block/), [Composer](https://slack.com/help/articles/202288908-Format-your-messages) |
| Microsoft Teams | Paste produces HTML and a text fallback. Test table rendering in the target Teams client. | [Composer formatting](https://support.microsoft.com/en-us/office/use-markdown-formatting-in-microsoft-teams-4d10c2cf-bfcd-45e1-a013-ddb9e60f9cee) |
| Google Chat | Human-paste markers and text rows. The API body explicitly sets MARKUP_SYNTAX_CHAT. Angle-bracket control syntax is made visible as text. | [Format messages](https://developers.google.com/workspace/chat/format-messages), [Google Chat REST discovery schema](https://chat.googleapis.com/$discovery/rest?version=v1) |
| Signal | Plain text. Users can select text and apply formatting in Signal. | [Text formatting](https://support.signal.org/hc/en-us/articles/6325622209178-Text-Formatting) |
| Threema | Star, underscore and tilde emphasis. Code becomes readable text. | [Markup](https://threema.com/en/faq/markup) |
| Viber | Emphasis and monospace markers. Tables become labeled rows. | [Viber chat help](https://help.viber.com/hc/en-us/articles/9423180947869-Chat-knowledge-base) |
| Discord | Composer adapts inline styles. API uses escaped text and an empty allowed_mentions.parse list. The 1000-unit source chunk permits up to 2000 units after escaping. | [Formatting](https://support.discord.com/hc/en-us/articles/210298617), [Create Message](https://docs.discord.com/developers/resources/message#create-message) |
| Email / generic HTML | Emit escaped semantic fragments. External images become links. Receiving editors choose the accepted tags. | Local fixtures and browser example |

Unrepresented features include native spoiler controls, interactive checkboxes, BBCode, attachments, provider-specific delivery metadata and live draft updates. Simple GFM task items use readable check marks. Tables with no body rows keep their headings. Client-level certification needs real receiving apps. No credentials or external message delivery are part of the library or its tests.

## Rendering a whole draft

Pass the complete Markdown document to `convert`. WhatsApp and Google Chat use bold headings at every level. With default options, each table row becomes one bullet with labeled fields:

```text
- Stop: Station · Time: 10:00
- Stop: Cafe · Time: 12:30
```

For narrow chat bubbles, the AI draft profile and explicit `tableMode: "cards"` put each field on its own line. A bold first-cell title can identify the card. Choose `tableMode: "code"` for pipe-separated rows in a code block. [AI draft and table options](api.md#ai-generated-composer-drafts)

A missing header uses its column number, an empty value displays as `—`, and a header-only table retains its headings. Named web links use `Label: URL` after destination validation. Email links keep the `Label (mailto:address)` form. A plain label matching the displayed hostname is omitted. With default options the URL retains its port, path, query and fragment. [AI draft cleanup](api.md) can remove recognized campaign parameters. When emphasis ends with a named link, the closing marker follows the label and colon. A bare destination can appear without emphasis so the marker stays clear of the URL.

| Markdown | Generated WhatsApp and Google Chat text |
|---|---|
| `See [docs](https://x.org).` | `See docs: https://x.org.` |
| `**[guide](https://y.org)**` | `*guide:* https://y.org` |
| `(see [faq](https://z.org))` | `(see faq: https://z.org)` |
| `[x.org](https://x.org/path?q=1)` | `https://x.org/path?q=1` |
| `[guide](https://y.org).com` | `guide: https://y.org .com` |

The fixtures verify generated draft strings and API bodies. Sentence punctuation stays next to the URL at the end of a sentence or before whitespace. Text that could extend a destination receives a separating space.

**WhatsApp for Android, 2026-11-30** (sent self-chat message, app version unrecorded). The visible link underline ended before the sentence period and closing parenthesis. In `*guide:* https://example.org/start`, the label and colon appeared bold and the URL was a separate link. Both `*Beispiel ✅*` and `*Beispiel* ✅` displayed the bold word and a visible check mark.

**Google Chat in Gmail for Android, 2026-11-30** (sent message, app version unrecorded). The visible underline ended before the sentence period and closing parenthesis. The label `guide:` appeared bold beside a separately underlined URL. Both emoji placements showed a bold word and a visible ✅. This observation covers the rendered message; copied link addresses and the web composer were not checked in this test.

Email drafts return semantic HTML and a readable text alternative with labeled rows. Plaintext uses those labels and paragraph breaks without chat markers. Applications select clipboard formats and handle conversion-limit errors. For Slack and Teams, test rich paste in the target editor separately from API delivery. The offline fixtures verify generated content; clipboard fidelity in individual client versions requires a paste test.

## Additional API content profiles

| Target | Output and limit |
|---|---|
| WhatsApp Cloud | messaging_product, type and text.body, with link previews disabled. Conservative 4096 UTF-16 units. [Meta text messages](https://developers.facebook.com/documentation/business-messaging/whatsapp/messages/text-messages) |
| Threema Basic Gateway | Form field text, at most 3500 UTF-8 bytes. The caller supplies the account mode, identity, recipient, credentials and form encoding. [Gateway API](https://gateway.threema.ch/en/developer/api) |
| Viber Bot | type and text, conservative 7000 UTF-16 units. The caller supplies sender and receiver. [REST Bot API](https://developers.viber.com/docs/api/rest-bot-api/) |
| Microsoft Teams / Graph | body.contentType=html and generated body.content. A local 24000-byte JSON budget leaves headroom for caller metadata. [Graph itemBody](https://learn.microsoft.com/en-us/graph/api/resources/itembody?view=graph-rest-1.0) |
| Google Chat | text and markupSyntax with MARKUP_SYNTAX_CHAT. Up to 32000 UTF-8 bytes for the encoded content body. Callers adding other fields must check the final envelope. [Message creation](https://developers.google.com/workspace/chat/create-messages) |

These five profiles reject an oversized body with LIMIT to preserve complete formatting boundaries. Automatic splitting is implemented for the other three API profiles. Signal exposes human-paste text in this library.

## Numeric emphasis and international links

WhatsApp drafts preserve `2*3*4` as arithmetic. Ordinary Markdown emphasis such as `*three*` becomes `_three_`. For an authored Latin-script hostname such as `müller.de`, the draft text shows the readable hostname while the HTML destination and message links use IDNA ASCII. Other script combinations retain the ASCII form in generated URL text. Authored link labels remain user content.
