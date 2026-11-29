# mdto-messages

[![Build and tests](https://github.com/jmeinke/mdto-messages/actions/workflows/check.yml/badge.svg)](https://github.com/jmeinke/mdto-messages/actions/workflows/check.yml)

Render an LLM’s Markdown response for the chat app or email editor where someone will read it. A single input can produce a WhatsApp draft, a Telegram Bot API body with UTF-16 entity offsets, a Slack Block Kit message, or an HTML email fragment. Independent TypeScript, Go and Python implementations run offline.

| Input or destination | Output for the same two words |
|---|---|
| Markdown | `**Ship** today` |
| WhatsApp or Google Chat draft | `*Ship* today` |
| Email | `<p><strong>Ship</strong> today</p>` |
| Telegram Bot API | `{"text":"Ship today","entities":[{"type":"bold","offset":0,"length":4}]}` |

[![npm version](https://img.shields.io/npm/v/mdto-messages)](https://www.npmjs.com/package/mdto-messages) [![PyPI version](https://img.shields.io/pypi/v/mdto-messages)](https://pypi.org/project/mdto-messages/) [![Go Reference](https://pkg.go.dev/badge/github.com/jmeinke/mdto-messages.svg)](https://pkg.go.dev/github.com/jmeinke/mdto-messages) [![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

## Try it in your browser

The [Google Chat converter](https://mdtochat.com/google-chat), [email converter](https://mdtoemail.com) and [plain-text converter](https://mdtoplaintext.com) use the TypeScript library in the browser for paragraphs with emphasis, plain headings and simple bullet lists. The sites handle the clipboard and render more complex layouts themselves.

## Get started

Choose the package for your application. Each implementation runs locally.

### Go

From a module using Go 1.26 or newer, run:

```sh
go get github.com/jmeinke/mdto-messages@v0.2.0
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
python -m pip install mdto-messages==0.2.0
```

```python
from mdto_messages import convert, to_messages

print(convert("**Ship** today", "google-chat").text)
body = to_messages("**Ship** today", "telegram").messages[0]
```

### TypeScript and JavaScript

Use Node.js 20.19 or newer.

```sh
npm install mdto-messages@0.2.0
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

For an application that only sends to Slack, Slack’s own Markdown block may already cover its rendering needs. mdto-messages is useful when the same response travels to several destinations, or when the application needs separate links, formatting entities, or diagnostics before sending. [Choosing a renderer](docs/alternatives.md) · [Platform details](docs/platforms.md) · [Examples for Telegram, Slack and email](docs/how-to.md) · [API reference](docs/api.md)

## Platform guides

- [How do I send Markdown to Telegram without parse mode?](docs/telegram.md)
- [How do I convert Markdown to Slack Block Kit?](docs/slack.md)
- [How do I produce both parts of an HTML email?](docs/email.md)
- [How do I send an LLM response to Discord with mentions disabled?](docs/discord.md)
- [Why do WhatsApp drafts use single asterisks?](docs/whatsapp.md)

## Compatibility and limits

Composer behavior varies by app and version. The repository tests output and request shapes locally. A diagnostic identifies a supported transformation that loses formatting. Choose the strict policy to reject such a conversion. The initial input limit is 32,768 UTF-16 units. Node, depth and output budgets also apply. [Limits and trust boundary](docs/security/threat-model.md) · [Benchmarks](docs/benchmarks/README.md)

Node 20.19 and Python 3.10 are compatibility floors for existing applications. CI also exercises Node 24 and Python 3.12. For a new deployment, choose a runtime receiving security updates from its provider.

Median conversion time for the 4,640-byte workload was 0.375 ms in TypeScript and 0.266 ms in Go on an Apple M5 Max. [Workload and measurements](docs/benchmarks/README.md)

During 0.x, a minor release may change a public API. Patch releases preserve public signatures. Breaking changes and migrations belong in the [changelog](CHANGELOG.md). Project code is licensed under [MIT](LICENSE).
