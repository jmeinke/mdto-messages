package mdto_test

import (
	"errors"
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

func ExampleToMessages_telegram() {
	batch, err := mdto.ToMessages("Ship **today**", mdto.Telegram)
	if err != nil {
		panic(err)
	}
	body := batch.Messages[0].(mdto.TelegramBody)
	fmt.Println(body.Text, body.Entities[0].Type)
	// Output: Ship today bold
}

func ExampleToMessages_slack() {
	batch, err := mdto.ToMessages("Ship **today**", mdto.Slack)
	if err != nil {
		panic(err)
	}
	body := batch.Messages[0].(mdto.SlackBody)
	fmt.Println(body.Text)
	fmt.Println(body.Blocks[0].Type)
	// Output:
	// Ship today
	// rich_text
}

func ExampleConvertWith() {
	_, err := mdto.ConvertWith("Ship today", mdto.Plaintext, mdto.Options{MaxInputLength: 5})
	fmt.Println(errors.Is(err, mdto.ErrLimit))
	// Output: true
}

func ExampleToMessages_typeSwitch() {
	for _, target := range []mdto.Target{mdto.Telegram, mdto.Slack} {
		batch, err := mdto.ToMessages("Ship **today**", target)
		if err != nil {
			panic(err)
		}
		for _, message := range batch.Messages {
			switch body := message.(type) {
			case mdto.TelegramBody:
				fmt.Println("Telegram entity:", body.Entities[0].Type)
			case mdto.SlackBody:
				fmt.Println("Slack block:", body.Blocks[0].Type)
			}
		}
	}
	// Output:
	// Telegram entity: bold
	// Slack block: rich_text
}
