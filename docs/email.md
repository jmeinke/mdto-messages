# Markdown to HTML email in TypeScript, Python and Go

Build the plain-text and HTML alternatives of a multipart email from the same input. Pass the HTML fragment to the email template and use the text version for readers that prefer it.

For `**Ship** today`, text is `Ship today`; html is `<p><strong>Ship</strong> today</p>`.

To paste a formatted draft into your email editor, [open the email converter](https://mdtoemail.com/).

## TypeScript

```ts
import { convert } from "mdto-messages";

const draft = convert("**Ship** today", "email");
console.log(draft.html);
```

## Python

```python
from mdto_messages import convert

draft = convert("**Ship** today", "email")
print(draft.html)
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
    draft, err := mdto.Convert("**Ship** today", mdto.Email)
    if err != nil {
        log.Fatal(err)
    }
    if draft.HTML != nil {
        fmt.Println(*draft.HTML)
    }
}
```

Supply addresses, subject, MIME encoding and delivery in your application. Email clients may change the visual appearance. [Platform reference](https://www.rfc-editor.org/rfc/rfc2046#section-5.1.4) · [API and limits](api.md)
