package buffer

import (
	"github.com/jmeinke/mdto-messages"
	"testing"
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
