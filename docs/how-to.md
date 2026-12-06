# Using converted drafts and API messages

[Telegram entities](telegram.md) · [Slack blocks](slack.md) · [HTML email](email.md) · [Discord bodies](discord.md) · [WhatsApp drafts](whatsapp.md)

## Send Telegram content through your bot

Build the content first so the library can calculate UTF-16 entity offsets and split a long response. Send the returned bodies in order using your bot client. Supply the chat ID in your application.

Choose the example for your SDK. [aiogram](../examples/python/aiogram_send.py) validates each entity with its Pydantic model. [python-telegram-bot](../examples/python/ptb_send.py) converts entity dictionaries into `MessageEntity` objects with `MessageEntity.de_list`. Both examples pass the resulting entities explicitly, leave parse mode unset, and send each body in order.

For `😀 **Ready**`, the bold entity starts at UTF-16 offset 3 and has length 5. The [offline tests](../examples/python/test_telegram_examples.py) exercise the SDK adapters without bot credentials.

## Post a Slack reply

```js
import { toMessages } from "mdto-messages";

const batch = toMessages("**Changes**\n\n- Fix the import\n- Add an example", "slack");
for (const body of batch.messages) {
  await slack.chat.postMessage({ ...body, channel });
}
```

The [complete Node example](../examples/slack/send.ts) uses Slack’s WebClient. Its [offline transport check](../examples/slack/check.mjs) verifies the serialized request bodies. Each part includes a notification and screen-reader fallback. To override it, put `text: summary` after `...body`. Escape literal ampersands and angle brackets in your own summary for Slack. The SDK client, channel selection and retry handling belong to the caller.

## Paste into Google Chat or prepare an API request

For a person pasting into Chat, use the draft text. For an integration that posts a response, keep both fields of the API body so Google Chat interprets its formatting markers.

```js
import { convert, toMessages } from "mdto-messages";

const markdown = "**Ready**";
const draft = convert(markdown, "google-chat");
console.log(draft.text); // *Ready*

const [body] = toMessages(markdown, "google-chat").messages;
console.log(body); // { text: "*Ready*", markupSyntax: "MARKUP_SYNTAX_CHAT" }
```

## Create a multipart email

```python
from email.message import EmailMessage
from mdto_messages import convert

draft = convert("**Ship** today", "email")
message = EmailMessage()
message.set_content(draft.text)
message.add_alternative(draft.html, subtype="html")
```

The HTML is a fragment. Apply your email template around it if you need branding or layout.

## Decide how to handle a loss of formatting

Readable output retains useful text when a destination cannot reproduce a feature. Inspect the returned diagnostics to decide what to display. With `policy="strict"`, a detected loss raises a conversion error before any messages are sent.

## Try the browser example offline

From the checkout, run `npm ci --ignore-scripts` and `npm run build:example`. Open `examples/dist/browser.html` in a browser or copy that single file to another machine. Select an email draft or a Telegram or Slack API body to inspect the result and its diagnostics. It includes its JavaScript and needs no server or network access.
