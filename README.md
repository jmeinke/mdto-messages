# mdto-messages

[![Build and tests](https://github.com/jmeinke/mdto-messages/actions/workflows/check.yml/badge.svg)](https://github.com/jmeinke/mdto-messages/actions/workflows/check.yml)
[![CodeQL](https://github.com/jmeinke/mdto-messages/actions/workflows/codeql.yml/badge.svg?branch=main)](https://github.com/jmeinke/mdto-messages/actions/workflows/codeql.yml)
[![Socket score for the npm package](https://badge.socket.dev/npm/package/mdto-messages/latest)](https://socket.dev/npm/package/mdto-messages)
[![npm version](https://img.shields.io/npm/v/mdto-messages)](https://www.npmjs.com/package/mdto-messages) [![PyPI version](https://img.shields.io/pypi/v/mdto-messages)](https://pypi.org/project/mdto-messages/) [![Go Reference](https://pkg.go.dev/badge/github.com/jmeinke/mdto-messages.svg)](https://pkg.go.dev/github.com/jmeinke/mdto-messages) [![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

Turn an AI answer into a draft someone can paste into a messenger, an HTML email, or a request body a bot can send. The TypeScript, Go and Python implementations run offline.

Suppose an assistant returns this release update:

```markdown
## Release update

| Task | Owner |
| --- | --- |
| Review | Sam |

Read the [release notes](https://example.org/notes).
```

With `convert(markdown, "whatsapp")`, the heading gets WhatsApp's bold markers, the table keeps its column labels, and the link stays visible:

```text
*Release update*

- Task: Review · Owner: Sam

Read the release notes: https://example.org/notes.
```

The same input and default options produce this text for Google Chat. A bot can instead request structured Telegram entities or Slack Block Kit messages with `toMessages`.

## Try it in your browser

The [WhatsApp converter](https://mdtochat.com/whatsapp), [Google Chat converter](https://mdtochat.com/google-chat), [email converter](https://mdtoemail.com) and [plain-text converter](https://mdtoplaintext.com) use the TypeScript library in your browser. Paste Markdown into the converter and copy the formatted draft.

## Use it as an agent skill

Ask “Format your last answer for WhatsApp” to get a copyable draft. The skill supports nine messengers, with rich paste for Slack and Teams. [Skill and downloads](https://mdtochat.com/skill) · [Installation and updates for each host](docs/agent-skill.md).

For the Claude and ChatGPT plugin packages, see the [directory packaging guide](docs/plugin-directories.md).

## Get started

Choose the package for your application. Each implementation runs locally.

### Go

From a module using Go 1.26 or newer, run:

```sh
go get github.com/jmeinke/mdto-messages
```

```go
import "github.com/jmeinke/mdto-messages"

draft, err := mdto.Convert("**Ship** today", mdto.WhatsApp)
if err != nil {
    return err
}
fmt.Println(draft.Text) // *Ship* today
```

### Python

Install into a Python 3.10+ environment:

```sh
python -m pip install mdto-messages
```

```python
from mdto_messages import convert, to_messages

print(convert("**Ship** today", "google-chat").text)
body = to_messages("**Ship** today", "telegram").messages[0]
```

### TypeScript and JavaScript

Use Node.js 20.19 or newer.

```sh
npm install mdto-messages
```

```js
import { convert, toMessages } from "mdto-messages";

console.log(convert("**Ship** today", "whatsapp").text);
const { messages } = toMessages("**Ship** today", "slack");
```

## Choose an output

Use `convert` for text or an HTML fragment a person can paste. Use `toMessages` (Go `ToMessages`, Python `to_messages`) for a provider’s API content. Your application supplies recipients, credentials, clipboard access and delivery.

| Destination | Draft | API content |
|---|---|---|
| WhatsApp, Google Chat, Discord, Telegram, Threema, Viber | Text with target-specific markers | Provider-specific body |
| Slack, Microsoft Teams | HTML and text fallback | Block Kit or Graph content |
| Signal, plaintext | Readable text | — |
| Email, HTML | Escaped HTML fragment and text | — |

A Slack bot can use the generated blocks for lists, quotes and links, inspect formatting diagnostics, and send long answers across multiple messages. [Choosing a renderer](docs/alternatives.md) covers Slack’s native Markdown block, mrkdwn strings and other single-platform options. See also the [platform details](docs/platforms.md), [integration examples](docs/how-to.md) and [API reference](docs/api.md).

### What survives in a draft?

| Markdown | Email, HTML and Teams | Slack composer | WhatsApp and Google Chat | Plaintext and Signal |
|---|---|---|---|---|
| Table | HTML table | Labeled rows | One bullet per row, with column names | Labeled rows |
| Task item | List with a check symbol | List with a check symbol | Text list with a check symbol | Text list with a check symbol |
| Code block | Preformatted code | Preformatted code | Fenced text when the content permits | Code text |
| Named web link | Clickable label | Clickable label | `Label: URL` | `Label (URL)` |
| Image | Link for an allowed destination | Link for an allowed destination | Description and address | Description and address |

The table describes default rendering. With `aiDraft: true`, text destinations stack labeled fields on separate lines. An explicit `tableMode: "code"` selects delimited code rows. [Table options](docs/api.md)

Drafts report transformations such as `TABLE_AS_ROWS` and `IMAGE_AS_LINK` in `diagnostics`. The [platform guide](docs/platforms.md) covers the other targets and API-specific behavior.

**Streaming LLM output.** Accumulate decoded chunks from one response up to the input limit and convert the complete Markdown once. A closing fence, emphasis delimiter or link definition in a later chunk can change how an earlier line renders. If you preview a partial response, convert the accumulated prefix again and replace the preview. Send API messages after the response is complete.

To inspect Telegram entities, Slack blocks and diagnostics locally, [build the offline browser playground](docs/how-to.md#try-the-browser-example-offline).

## Platform guides

- [How do I send Markdown to Telegram without parse mode?](docs/telegram.md)
- [How do I convert Markdown to Slack Block Kit?](docs/slack.md)
- [How do I produce both parts of an HTML email?](docs/email.md)
- [How do I send an LLM response to Discord with mentions disabled?](docs/discord.md)
- [Why do WhatsApp drafts use single asterisks?](docs/whatsapp.md)

## Compatibility and limits

Composer behavior varies by app and version. The repository tests output and request shapes locally. A diagnostic identifies a supported transformation that loses formatting. Choose the strict policy to reject such a conversion. The initial input limit is 32,768 UTF-16 units. Node, depth and output budgets also apply. [Limits and trust boundary](docs/security/threat-model.md) · [Benchmarks](docs/benchmarks/README.md)

Node 20.19 and Python 3.10 are compatibility floors for existing applications. CI also exercises Node 24 and Python 3.12, 3.13 and 3.14. For a new deployment, choose a runtime receiving security updates from its provider.

CI covers Node.js and bundled browser ESM. Bun, Deno and edge workers are outside the CI matrix.

Before 1.0, we plan to verify representative drafts in the receiving apps and document which output details consumers can rely on across releases. We will group planned changes to rendered output into minor releases and reserve patches for corrections to existing behavior.

During 0.x, a minor release may change a public API. Patch releases preserve public signatures. Breaking changes and migrations belong in the [changelog](CHANGELOG.md). Project code is licensed under [MIT](LICENSE).
