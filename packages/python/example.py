from mdto_messages import convert, to_messages

draft = convert("Please **review**.", "whatsapp")
assert draft.text == "Please *review*."
print(draft.text)

message = to_messages("😀 **Ready**", "telegram").messages[0]
assert message["entities"] == [{"type": "bold", "offset": 3, "length": 5}]
print(message)
