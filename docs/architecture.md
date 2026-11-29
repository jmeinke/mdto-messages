# Architecture

Each language uses a native Markdown parser. Its adapter renders a readable text fallback and, for rich targets, an escaped HTML fragment. The internal document tree provides a parser-independent vocabulary for links, inline styles, blocks and tables. See the [v1 schema](../spec/ir/v1.schema.json).

Messaging adapters consume normalized content. Telegram entity offsets use UTF-16 units. Slack builds Block Kit rich-text elements. Discord escapes user-authored control syntax and disables automatic mentions. Callers receive data and handle transport or clipboard operations separately.

Corpus fixtures specify expected behavior in all three implementations. A differential driver compares their trees, paste outputs and API bodies for the same inputs. Each parser has independent traversal and allocation limits. [Security boundaries](security/threat-model.md)
