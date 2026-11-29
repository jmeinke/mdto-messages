# Capability evidence

F = present in inspected interface, P = narrower implementation, U = unverified, – = absent from the inspected target enum. No cell asserts real-client paste compatibility.

| Project | Batch Markdown tree/tokens | Chat paste | Telegram API | Slack API | Streaming/splitting | HTML |
|---|---|---|---|---|---|---|
| Marked | F | U | U | U | U | F |
| remark | F | U | U | U | U | U |
| mdwire | P | U | F | F | F | F |
| markdown-to | F | P | U | – | U | U |
| telegramify-markdown | P | U | F | U | P | U |
| markdown-to-whatsapp | U | P | U | U | U | U |
| markdown-it-py | F | U | U | U | U | F |
| slackify-markdown 5.0.0 | F (remark AST) | U | U | F (mrkdwn text) | U | U |
| markdown-to-slack-blocks | P (inline/block parser) | U | U | F (Block Kit) | U | U |
| Goldmark | F (Go AST) | U | U | U | U | F |
| Python-Markdown | F (element tree) | U | U | U | U | F |
| MJML | – (layout markup) | – | – | – | U | F (email layouts) |
| pulldown-cmark | F (event stream) | U | U | U | U | F |

For source revisions and scope see [survey](ecosystem-research.md).
