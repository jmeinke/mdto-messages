# Markdown to Telegram entities in TypeScript, Python and Go

Send Markdown to the Telegram Bot API with explicit formatting entities. Passing the returned text and entities together preserves formatting when the input contains emoji.

For `😀 **Ready**`, text is `😀 Ready`; the bold entity starts at UTF-16 offset 3 and has length 5.

For a message you want to paste yourself, [format a Telegram draft](https://mdtochat.com/telegram).

## TypeScript

```ts
import { toMessages } from "mdto-messages";

const batch = toMessages("😀 **Ready**", "telegram");
console.log(batch.messages);
```

## Python

```python
from mdto_messages import to_messages

batch = to_messages("😀 **Ready**", "telegram")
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
    batch, err := mdto.ToMessages("😀 **Ready**", mdto.Telegram)
    if err != nil {
        log.Fatal(err)
    }
    fmt.Println(batch.Messages)
}
```

Supply the chat ID in your bot client. Omit parse_mode and send bodies in order. The library budgets 4096 UTF-16 units per body. [Platform reference](https://core.telegram.org/bots/api#sendmessage) · [API and limits](api.md)
