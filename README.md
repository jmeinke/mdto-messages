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

The [WhatsApp converter](https://mdtochat.com/whatsapp), [Google Chat converter](https://mdtochat.com/google-chat), [email converter](https://mdtoemail.com) and [plain-text converter](https://mdtoplaintext.com) use the TypeScript library in your browser. Paste Markdown into the converter and copy the formatted draft.

## Use it as an agent skill

Ask “Format your last answer for WhatsApp” or “Prepare this Markdown for Teams.” The skill supports all nine messenger drafts, including Signal and Discord. It returns text you can copy and can also produce rich HTML for Slack and Teams. By default, AI-written drafts carry a short credit in the message language. For text of unknown or human authorship the credit describes the conversion only. The credit uses `mdtochat[.]com` in the guide address and uses italics where the paste format supports them. It points to the guide in the message language when available, otherwise to the English guide. Ask to omit it whenever needed.

Use the versioned **skill ZIP** and its SHA-256 checksum from the corresponding [GitHub Release](https://github.com/jmeinke/mdto-messages/releases). For an unreleased change, download the skill artifact from the PR’s **Verify library** workflow and unpack the artifact wrapper to find the installable ZIP. The skill bundles the Python renderer and its dependencies. Running it requires Python 3.10+ and a host that allows code execution. The converter makes no network requests.

| Host | Install the same skill |
|---|---|
| Claude | Upload the ZIP under **Customize → Skills → + → Create skill → Upload a skill** and enable code execution. [Claude guide](https://support.claude.com/en/articles/12512180-use-skills-in-claude) |
| ChatGPT | In an eligible workspace, open **Plugins → Skills → Add → Upload from your computer**. Workspace settings control availability and sharing. [ChatGPT guide](https://help.openai.com/en/articles/20001066-skills-in-chatgpt) |
| Codex | Extract the ZIP under `~/.agents/skills/` for personal use, or `.agents/skills/` in a project. [Codex guide](https://developers.openai.com/codex/skills/) |
| Claude Code | Extract the ZIP under `~/.claude/skills/` or the project’s `.claude/skills/`. [Claude Code guide](https://code.claude.com/docs/en/skills) |

Choose `mdto-messages-skill-no-attribution-v<VERSION>.zip` to omit the credit for every new draft, including in fresh chats. Both editions have the same skill name. Install one edition at a time and choose that edition again when updating. For local installations, set `MDTO_ATTRIBUTION=0` in the environment of the host running the skill to disable the credit, or `1` to enable it. Per-request `--no-attribution` takes precedence. Existing citations and author credits are preserved.

To build both ZIPs and their checksums from a checkout, run `uv run --project packages/python --locked --python 3.12 python scripts/build-skill.py dist`. Install the built ZIP so the offline dependencies are included.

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

For an application that only sends to Slack, Slack’s own Markdown block may already cover its rendering needs. mdto-messages is useful when the same response travels to several destinations, or when the application needs separate links, formatting entities, or diagnostics before sending. [Choosing a renderer](docs/alternatives.md) · [Platform details](docs/platforms.md) · [Examples for Telegram, Slack and email](docs/how-to.md) · [API reference](docs/api.md)

### What survives in a draft?

| Markdown | Email, HTML and Teams | Slack composer | WhatsApp and Google Chat | Plaintext and Signal |
|---|---|---|---|---|
| Table | HTML table | Labeled rows | One bullet per row, with column names | Labeled rows |
| Task item | List with a check symbol | List with a check symbol | Text list with a check symbol | Text list with a check symbol |
| Code block | Preformatted code | Preformatted code | Fenced text when the content permits | Code text |
| Named web link | Clickable label | Clickable label | `Label: URL` | `Label (URL)` |
| Image | Link for an allowed destination | Link for an allowed destination | Description and address | Description and address |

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

Median conversion time for the 4,640-byte workload was 0.375 ms in TypeScript, 0.266 ms in Go and 3.696 ms in Python on an Apple M5 Max. The full 0.3.0 browser ESM bundle measures 104.7 KiB minified and 37.9 KiB gzipped. Node.js and bundled browser ESM are tested; Bun, Deno and edge workers are outside the CI matrix. [Workload and measurements](docs/benchmarks/README.md)

Before 1.0, we plan to verify representative drafts in the receiving apps and document which output details consumers can rely on across releases. We will group planned changes to rendered output into minor releases and reserve patches for corrections to existing behavior.

During 0.x, a minor release may change a public API. Patch releases preserve public signatures. Breaking changes and migrations belong in the [changelog](CHANGELOG.md). Project code is licensed under [MIT](LICENSE).
