# Markdown to Discord message bodies in TypeScript, Python and Go

Convert a Markdown reply into Discord API content. The generated allowed_mentions field disables automatic parsing of mentions.

For `Hello @everyone`, the message body includes `allowed_mentions: { parse: [] }`.

## TypeScript

```ts
import { toMessages } from "mdto-messages";

const batch = toMessages("Hello @everyone", "discord");
console.log(batch.messages);
```

## Python

```python
from mdto_messages import to_messages

batch = to_messages("Hello @everyone", "discord")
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
    batch, err := mdto.ToMessages("Hello @everyone", mdto.Discord)
    if err != nil {
        log.Fatal(err)
    }
    fmt.Println(batch.Messages)
}
```

Preserve allowed_mentions when passing the body to the client. The library splits long content to fit the 2,000 UTF-16-unit message budget. [Platform reference](https://docs.discord.com/developers/resources/message#create-message) · [API and limits](api.md)
