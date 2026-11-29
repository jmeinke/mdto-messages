package main

import (
	"fmt"
	"github.com/jmeinke/mdto-messages"
)

func main() {
	draft, err := mdto.Convert("Review the **draft**.", mdto.WhatsApp)
	if err != nil {
		panic(err)
	}
	fmt.Println(draft.Text)
}
