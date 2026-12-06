# mdto-messages

[![npm version](https://img.shields.io/npm/v/mdto-messages)](https://www.npmjs.com/package/mdto-messages)

Format LLM Markdown for WhatsApp, Google Chat, Telegram, Slack, Discord, Microsoft Teams, Signal, Threema and Viber. Also generate Telegram entities, Slack Block Kit and email HTML. One input can serve a chat composer, a bot or an email template. The TypeScript package runs offline in Node.js 20.19+ and in browser bundles.

```sh
npm install mdto-messages
```

Try the draft formatters for [WhatsApp](https://mdtochat.com/whatsapp) and [Google Chat](https://mdtochat.com/google-chat) in your browser.

## Choose an operation

Use `convert(markdown, target)` for a **draft**. Targets are `plaintext`, `html`, `email`, `whatsapp`, `threema`, `signal`, `viber`, `google-chat`, `discord`, `telegram`, `teams` and `slack`. For email, use both the returned `text` and `html` to build a multipart message.

Use `toMessages(markdown, target)` for ordered **message bodies**. Supported targets are Telegram, Slack, Discord, WhatsApp, Google Chat, Teams, Viber and Threema. Your application supplies recipients, credentials and delivery. Long Telegram, Slack and Discord responses can span several bodies.

```js
import { convert, toMessages } from "mdto-messages";

const markdown = "## Release update\n\n| Task | Owner |\n| --- | --- |\n| Review | Sam |";
const draft = convert(markdown, "whatsapp");
console.log(draft.text);
// *Release update*
//
// - Task: Review · Owner: Sam

const telegram = toMessages("😀 **Ship**", "telegram");
console.log(telegram.messages[0].entities);
// [{ type: "bold", offset: 3, length: 4 }]

const slack = toMessages("- Review\n- Ship", "slack");
console.log(slack.messages[0].blocks[0].type); // rich_text
```

For AI answers containing formulas or source citations, pass `{ aiDraft: true }` to `convert`. The [messenger skill](https://mdtochat.com/skill) uses the library to prepare drafts inside supported assistants.

The default readable policy returns diagnostics when a target loses formatting. Use the strict policy when your application must reject such input. Each call accepts a bounded Markdown string, and clipboard access stays in the calling application.

[API reference](https://github.com/jmeinke/mdto-messages/blob/main/docs/api.md) · [Platform guides](https://github.com/jmeinke/mdto-messages/blob/main/docs/how-to.md) · [Changelog](https://github.com/jmeinke/mdto-messages/blob/main/CHANGELOG.md)
