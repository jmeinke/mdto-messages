# Markdown to Slack Block Kit in TypeScript, Python and Go

Use rich-text blocks for structured messages. The batch keeps lists, quotations and code in their native Slack shapes wherever possible.

For `**Ship** today`, the first block has type `rich_text` and contains a bold run for `Ship`.

To paste into the Slack composer, [format a Slack draft](https://mdtochat.com/slack).

## TypeScript

```ts
import { toMessages } from "mdto-messages";

const batch = toMessages("**Ship** today", "slack");
console.log(batch.messages);
```

## Python

```python
from mdto_messages import to_messages

batch = to_messages("**Ship** today", "slack")
print(batch.messages)
```

## Go

```go
package main

import (
    "fmt"
    "log"

    "github.com/jmeinke/mdto-messages"
)

func main() {
    batch, err := mdto.ToMessages("**Ship** today", mdto.Slack)
    if err != nil {
        log.Fatal(err)
    }
    fmt.Println(batch.Messages)
}
```

Supply a channel when calling chat.postMessage. Since 0.2.0 each part includes its own text summary for screen readers and notifications. Send split bodies in order. [Platform reference](https://docs.slack.dev/reference/methods/chat.postMessage/) · [API and limits](api.md)
