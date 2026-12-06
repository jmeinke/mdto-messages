# Choosing a Markdown renderer

Use mdto-messages when one Markdown response needs multiple destinations: a human-readable draft, an HTML email fragment or a provider-specific request body. The shared fixtures cover the parts of each native parser that the three implementations promise in common.

| Application | Alternative worth considering |
|---|---|
| Render Markdown in Slack | Slack's [Markdown block](https://docs.slack.dev/reference/block-kit/blocks/markdown-block/) lets the service handle formatting. Use Block Kit rich text when you need explicit lists, quotes and links. |
| A Slack integration that accepts a `mrkdwn` string | [slackify-markdown](https://github.com/jsarafajr/slackify-markdown) converts Markdown to Slack markup. The mdto-messages Slack API target returns Block Kit bodies and notification text for `chat.postMessage`. |
| A Telegram-only Python bot | [telegramify-markdown](https://github.com/sudoskys/telegramify-markdown) focuses on Telegram. mdto-messages returns entity offsets and bodies for callers that also serve other destinations. |
| A site that only produces HTML | [Marked](https://marked.js.org/), [markdown-it-py](https://markdown-it-py.readthedocs.io/) and [Goldmark](https://github.com/yuin/goldmark) expose their native parser and renderer APIs. |
| A designed transactional email | [MJML](https://mjml.io/) provides responsive email layouts. A fragment from mdto-messages can supply the message content inside an application-owned template. |
