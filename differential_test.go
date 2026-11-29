package mdto

import (
	"encoding/json"
	"flag"
	"os"
	"testing"
)

var (
	probeInput  = flag.String("mdto-input", "", "path to the differential test input JSON")
	probeOutput = flag.String("mdto-output", "", "path for the Go differential test results")
)

// TestDifferentialProbe exposes intermediate trees only to the cross-language test.
func TestDifferentialProbe(t *testing.T) {
	if *probeInput == "" && *probeOutput == "" {
		t.Skip("run via scripts/differential.py")
	}
	data, err := os.ReadFile(*probeInput)
	if err != nil {
		t.Fatal(err)
	}
	var inputs []string
	if err := json.Unmarshal(data, &inputs); err != nil {
		t.Fatal(err)
	}

	rows := make([][]any, 0, len(inputs))
	for i, source := range inputs {
		tree, err := parseDocument(source, Options{})
		if err != nil {
			t.Fatalf("input %d: %v", i, err)
		}
		row := []any{tree}
		for _, target := range []Target{Plaintext, WhatsApp, GoogleChat} {
			for _, policy := range []Policy{Compact, Readable} {
				draft, err := ConvertWith(source, target, Options{Policy: policy})
				if err != nil {
					t.Fatalf("input %d, %s draft: %v", i, target, err)
				}
				row = append(row, draft.Text)
			}
		}
		for _, target := range []Target{Telegram, Slack, Discord, GoogleChat} {
			batch, err := ToMessages(source, target)
			if err != nil {
				t.Fatalf("input %d, %s message: %v", i, target, err)
			}
			row = append(row, batch)
		}
		rows = append(rows, row)
	}
	data, err = json.Marshal(rows)
	if err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(*probeOutput, data, 0600); err != nil {
		t.Fatal(err)
	}
}
