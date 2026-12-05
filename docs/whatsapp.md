# Markdown to WhatsApp draft formatting in TypeScript, Python and Go

Paste a converted draft into WhatsApp when an LLM returns double asterisks around bold words. WhatsApp represents bold in the composer with single asterisks.

For `**Ship** today`, the draft contains `*Ship* today`.

[Try the WhatsApp draft in your browser](https://mdtochat.com/whatsapp).

## TypeScript

```ts
import { convert } from "mdto-messages";

const draft = convert("**Ship** today", "whatsapp");
console.log(draft.text);
```

## Python

```python
from mdto_messages import convert

draft = convert("**Ship** today", "whatsapp")
print(draft.text)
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
    draft, err := mdto.Convert("**Ship** today", mdto.WhatsApp)
    if err != nil {
        log.Fatal(err)
    }
    fmt.Println(draft.Text)
}
```

Use the draft for manual paste. To build a WhatsApp Cloud API message body, call toMessages with the same target and supply the recipient yourself. [Platform reference](https://faq.whatsapp.com/539178204879377) · [API and limits](api.md)
