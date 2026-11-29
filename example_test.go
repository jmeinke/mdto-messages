package mdto_test

import (
	"fmt"

	"github.com/jmeinke/mdto-messages"
)

func ExampleConvert() {
	draft, err := mdto.Convert("Review the **draft**.", mdto.WhatsApp)
	if err != nil {
		panic(err)
	}
	fmt.Println(draft.Text)
	// Output: Review the *draft*.
}

func ExampleToMessages() {
	batch, err := mdto.ToMessages("Ship **today**", mdto.Telegram)
	if err != nil {
		panic(err)
	}
	body := batch.Messages[0].(mdto.TelegramBody)
	fmt.Println(body.Text, body.Entities[0].Type)
	// Output: Ship today bold
}
