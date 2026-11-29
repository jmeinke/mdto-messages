// Standalone conformance driver. JSON enters on stdin and results leave on stdout.
package main

import (
	"encoding/json"
	"github.com/jmeinke/mdto-messages"
	"os"
)

func main() {
	var inputs []string
	if e := json.NewDecoder(os.Stdin).Decode(&inputs); e != nil {
		panic(e)
	}
	rows := make([]any, 0, len(inputs))
	for _, s := range inputs {
		r, e := mdto.ParseDocument(s)
		if e != nil {
			panic(e)
		}
		values := []any{r}
		for _, t := range []string{"plaintext", "whatsapp", "google-chat"} {
			for _, policy := range []string{"compact", "readable"} {
				draft, err := mdto.ConvertWith(s, mdto.Target(t), mdto.Options{Policy: mdto.Policy(policy)})
				if err != nil {
					panic(err)
				}
				values = append(values, draft.Text)
			}
		}
		for _, t := range []string{"telegram", "slack", "discord", "google-chat"} {
			batch, err := mdto.ToMessages(s, mdto.Target(t))
			if err != nil {
				panic(err)
			}
			values = append(values, batch)
		}
		rows = append(rows, values)
	}
	if e := json.NewEncoder(os.Stdout).Encode(rows); e != nil {
		panic(e)
	}
}
