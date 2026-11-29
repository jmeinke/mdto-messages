# mdto-messages

[![Build and tests](https://github.com/jmeinke/mdto-messages/actions/workflows/check.yml/badge.svg)](https://github.com/jmeinke/mdto-messages/actions/workflows/check.yml)

Render an LLM’s Markdown response for the chat app or email editor where someone will read it. A single input can produce a WhatsApp draft, a Telegram Bot API body with UTF-16 entity offsets, a Slack Block Kit message, or an HTML email fragment. Independent TypeScript, Go and Python implementations run offline.

| Input or destination | Output for the same two words |
|---|---|
| Markdown | `**Ship** today` |
| WhatsApp or Google Chat draft | `*Ship* today` |
| Email | `<p><strong>Ship</strong> today</p>` |
| Telegram Bot API | `{"text":"Ship today","entities":[{"type":"bold","offset":0,"length":4}]}` |

## Try it in your browser

The [Google Chat converter](https://mdtochat.com/google-chat), [email converter](https://mdtoemail.com) and [plain-text converter](https://mdtoplaintext.com) use the TypeScript library in the browser for paragraphs with emphasis, plain headings and simple bullet lists. The sites handle the clipboard and render more complex layouts themselves.

## Get started

The current source is available on GitHub. These commands work before the first npm or PyPI publication.

For reproducible source installs, replace `main` in the Go and Python commands with a full commit SHA. For npm, check out the same revision before building the tarball.

### Go

From a module using Go 1.26 or newer, run:

```sh
go get github.com/jmeinke/mdto-messages@main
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
python -m pip install 'mdto-messages @ git+https://github.com/jmeinke/mdto-messages.git@main#subdirectory=packages/python'
```

```python
from mdto_messages import convert, to_messages

print(convert("**Ship** today", "google-chat").text)
body = to_messages("**Ship** today", "telegram").messages[0]
```

### TypeScript and JavaScript

Build an npm tarball once from the checkout, then install the tarball in your application. Use Node 20.19 or newer.

```sh
git clone https://github.com/jmeinke/mdto-messages.git
cd mdto-messages
npm ci --ignore-scripts
npm run build
npm pack --ignore-scripts
```

From your application, run `npm install /path/to/mdto-messages/mdto-messages-0.1.0.tgz`.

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

## Compatibility and limits

Composer behavior varies by app and version. The repository tests output and request shapes locally. A diagnostic identifies a supported transformation that loses formatting. Choose the strict policy to reject such a conversion. The initial input limit is 32,768 UTF-16 units. Node, depth and output budgets also apply. [Limits and trust boundary](docs/security/threat-model.md) · [Benchmarks](docs/benchmarks/README.md)

Node 20.19 and Python 3.10 are compatibility floors for existing applications. CI also exercises Node 24 and Python 3.12. For a new deployment, choose a runtime receiving security updates from its provider.

Median conversion time for the 4,640-byte workload was 0.375 ms in TypeScript and 0.266 ms in Go on an Apple M5 Max. [Workload and measurements](docs/benchmarks/README.md)

During 0.x, a minor release may change a public API. Patch releases preserve public signatures. Breaking changes and migrations belong in the [changelog](CHANGELOG.md). Project code is licensed under [MIT](LICENSE).
