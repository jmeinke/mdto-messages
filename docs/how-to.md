# Common conversions

## Send Telegram content through your bot

Build the content first so the library can calculate UTF-16 entity offsets and split a long response. Send the returned bodies in order using your bot client. Supply the chat ID in your application.

```python
from mdto_messages import to_messages

batch = to_messages("😀 **Ready**", "telegram")
for body in batch.messages:
    await bot.send_message(chat_id=chat_id, **body)
```

The resulting entity has offset 3 and length 5. A supplementary Unicode character occupies two UTF-16 units. Use the returned entities directly and leave parse mode unset.

## Post a Slack reply

```js
import { toMessages } from "mdto-messages";

const batch = toMessages("**Changes**\n\n- Fix the import\n- Add an example", "slack");
for (const body of batch.messages) {
  await slack.chat.postMessage({ channel, text: "Changes to the import and example", ...body });
}
```

Choose a meaningful plain-text fallback for notifications and screen readers. The SDK client, channel selection and retry handling belong to the caller.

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

From the checkout, run `npm ci --ignore-scripts` and `npm run build:example`. Open `examples/dist/browser.html` in a browser or copy that single file to another machine. It includes its JavaScript and needs no server or network access.
