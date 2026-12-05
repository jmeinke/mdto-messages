# mdto-messages for Python

Convert a Markdown draft into text for a chat composer, safe HTML for email, or JSON-ready request bodies for messaging APIs. Conversion runs locally. Python 3.10 or newer is required.

## Install

```sh
python -m pip install mdto-messages
```

[PyPI versions](https://pypi.org/project/mdto-messages/) · [Source repository](https://github.com/jmeinke/mdto-messages)

## Convert a draft

```python
from mdto_messages import convert, to_messages

draft = convert("Please **review**.", "whatsapp")
assert draft.text == "Please *review*."

message = to_messages("😀 **Ready**", "telegram").messages[0]
assert message["entities"] == [{"type": "bold", "offset": 3, "length": 5}]
```

`convert(markdown, target="plaintext")` returns `text`, optional `html`, `format`, `target`, and `diagnostics`. Draft targets are `plaintext`, `html`, `email`, `whatsapp`, `threema`, `viber`, `google-chat`, `signal`, `discord`, `telegram`, `slack`, and `teams`.

`to_messages(markdown, target)` returns an ordered list of message bodies in `messages`, plus `diagnostics`. API targets are `whatsapp`, `threema`, `viber`, `google-chat`, `discord`, `telegram`, `slack`, and `teams`. Each body can be passed to `json.dumps`. Slack bodies include a per-message `text` fallback for notifications and screen readers. It escapes Slack control characters, abbreviates previews that exceed 3,900 UTF-16 units after escaping, and adds part numbers to multipart replies. The rich-text blocks retain the full message. The caller provides delivery, credentials and recipient information.

Both functions accept keyword-only `policy` and `max_input_length`. The default `readable` policy preserves paragraph spacing. `compact` reduces spacing, and `strict` raises an error when formatting must be simplified. Diagnostics describe each adjustment with a stable `code`, `severity`, and suggested `action`. The default limit is 32,768 UTF-16 code units. Set a value from 1 through 131,072 to adjust it. Rendering and platform-specific size limits also apply.

Catch `ConversionError` and check `exc.code`: `INVALID_INPUT` denotes invalid Markdown input or options, `UNKNOWN_TARGET` an unsupported target, `LIMIT` an exceeded resource or payload bound, and `LOSS` an adjustment that strict policy rejects.

Paste the Markdown from the Python example into the [WhatsApp converter](https://mdtochat.com/whatsapp) to try the draft in your browser. You can also format [other chat drafts](https://mdtochat.com/), [email](https://mdtoemail.com/) and [plain text](https://mdtoplaintext.com/).
