# mdto-messages

Turn a Markdown answer into a draft you can paste into WhatsApp, Google Chat, Telegram, Slack, Discord, Teams, Signal, Threema or Viber. The skill converts lists, emphasis, links and code using the chosen messenger’s formatting. Ask for HTML when you want a rich-text draft for Slack or Teams.

## Try it

- “Format this for WhatsApp: **Friday** starts at 10.”
- “Prepare this list for Google Chat: two tasks, *review the agenda* and **send the notes**.”
- “Make a rich-text Teams draft from this Markdown: **Release notes** with [details](https://example.org/notes).”

Claude returns the result for you to review and send. The standard package adds a short localized formatting credit. Ask to omit it for one draft, or install the no-attribution package to omit it by default. In a local session, an explicit copy request can use an available clipboard tool. In a hosted session, copy the result from the conversation.

## Data handling

The bundled Python converter reads the supplied message from standard input and writes its result to standard output. It runs in the host’s execution environment. It makes no network requests, sends no messages and keeps no copy of your text. Claude manages the conversation, any generated files and access to clipboard tools under your account and workspace settings.

## Troubleshooting

If Claude cannot run the converter, check that code execution is enabled and Python 3.10 or later is available. You can also paste your Markdown into the [web converter](https://mdtochat.com). Report unexpected formatting with a short, synthetic example in [GitHub Issues](https://github.com/jmeinke/mdto-messages/issues). Use the [private reporting channel](https://github.com/jmeinke/mdto-messages/security/advisories/new) for security issues.
