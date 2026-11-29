# Decisions for the first reference implementation

Initial parser research favored a mature GFM lexer. The implementation subsequently added dedicated footnote and character-reference handling after behavioral checks exposed loss in the prototype. The decisions below describe the current package.

Official contracts: [Telegram MessageEntity](https://core.telegram.org/bots/api#messageentity), [Slack message formatting](https://docs.slack.dev/messaging/formatting-message-text/), [Google Chat formatting](https://developers.google.com/workspace/chat/format-messages).

## Implemented decisions

| Subsystem | Decision and tradeoff |
|---|---|
| Parser / IR | Use Marked plus footnote tokens, Goldmark and markdown-it-py. Expose a closed semantic tree after normalization. Marked alone lost citations. The shared corpus detects divergence across native parsers. |
| WhatsApp / human paste | Generate documented markers and labeled table rows. Width-dependent grids assume a client font and available viewport. |
| Telegram | Use explicit UTF-16 entity ranges for API bodies and separate composer markers for paste. This avoids MarkdownV2 escaping ambiguity. |
| Slack | Use structured Block Kit rich text for API content and HTML with text fallback for paste. Known destinations stay link fields; mentions are never synthesized. |
| Teams / email | Produce a semantic HTML fragment with real tables. Full email template compilers and transport SDKs exceed this boundary. |
| Plain text / tables | Preserve URLs, labels and numbered sources. Row labels survive narrow windows; cards expand output, so table shape and repeated header cost are bounded. |
| Splitting / streaming | Split rendered messages on scalar boundaries, remap styles and retain text order. A capped UTF-8 buffer accepts arbitrary chunk boundaries. Incremental preview requires a separate parser and remains deferred. |
| Diagnostics | Provide stable, input-free warning IDs and a versioned catalog of severity and performed transformation. Strict policy rejects reported degradation. |

The candidate snapshot file records source paths, repository revisions, activity, test-related paths and selected symbols. Source-path counts do not measure test coverage or quality. External advisories for comparison-only projects have not been certified. Released dependencies receive the release scans.
