package buffer

import (
	"errors"
	"testing"

	"github.com/jmeinke/mdto-messages"
)

func TestChunkBoundaries(t *testing.T) {
	s := "👩🏽‍💻 **hello**"
	want, e := mdto.Convert(s, mdto.Plaintext)
	if e != nil {
		t.Fatal(e)
	}
	for i := 0; i <= len(s); i++ {
		var b DraftBuffer
		if e = b.Append([]byte(s[:i])); e != nil {
			t.Fatal(e)
		}
		if e = b.Append([]byte(s[i:])); e != nil {
			t.Fatal(e)
		}
		got, e := b.Finish(mdto.Plaintext)
		if e != nil || got.Text != want.Text {
			t.Fatalf("cut %d", i)
		}
	}
}

func TestFinishWithAppliesOptionsAndCloses(t *testing.T) {
	var b DraftBuffer
	if err := b.Append([]byte("**styled**")); err != nil {
		t.Fatal(err)
	}
	_, err := b.FinishWith(mdto.Plaintext, mdto.Options{Policy: mdto.Strict})
	if !errors.Is(err, mdto.ErrLoss) {
		t.Fatalf("strict finish returned %v", err)
	}
	if _, err := b.Finish(mdto.Plaintext); !errors.Is(err, mdto.ErrInvalidInput) {
		t.Fatalf("second finish returned %v", err)
	}
}
