# mdto-messages

[![npm](https://img.shields.io/npm/v/mdto-messages)](https://www.npmjs.com/package/mdto-messages)

Render Markdown as a messaging draft, HTML email fragment or provider API body. Conversion runs locally in Node and modern browsers.

```sh
npm install mdto-messages
```

```js
import { convert, toMessages } from "mdto-messages";

const draft = convert("**Ship** today", "whatsapp");
console.log(draft.text); // *Ship* today

const { messages, diagnostics } = toMessages("**Ship** today", "telegram");
console.log(messages[0].entities); // [{ type: "bold", offset: 0, length: 4 }]
```

The application supplies recipients, credentials, delivery and clipboard access.
[API and limits](https://github.com/jmeinke/mdto-messages/blob/main/docs/api.md) · [Examples](https://github.com/jmeinke/mdto-messages/blob/main/docs/how-to.md) · [MIT](https://github.com/jmeinke/mdto-messages/blob/main/LICENSE)
