package mdto

import (
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"reflect"
	"slices"
	"strings"
	"testing"
	"unicode/utf8"
)

type fixture struct {
	Name, Input, Text, HTML string
	Warnings, TextWarnings  []string
}

func readRepositoryFixture(t testing.TB, path string) []byte {
	t.Helper()
	data, err := os.ReadFile(path)

	if err != nil {
		t.Fatal(err)
	}
	return data
}

func TestConformance(t *testing.T) {
	b := readRepositoryFixture(t, "spec/conformance.json")
	var fs []fixture
	if err := json.Unmarshal(b, &fs); err != nil {
		t.Fatal(err)
	}
	for _, f := range fs {
		for _, target := range []string{"email", "html", "plaintext"} {
			t.Run(f.Name+"/"+target, func(t *testing.T) {
				r, e := Convert(f.Input, Target(target))
				w := f.Warnings
				if target == "plaintext" && f.TextWarnings != nil {
					w = f.TextWarnings
				}
				if e != nil || r.Text != f.Text || !slices.Equal(codes(r.Diagnostics), w) || target != "plaintext" && (r.HTML == nil || *r.HTML != f.HTML) {
					t.Fatalf("text=%q html=%v warnings=%v error=%v", r.Text, r.HTML, codes(r.Diagnostics), e)
				}
			})
		}
	}
}
func TestDefaultInputBoundary(t *testing.T) {
	atLimit := strings.Repeat("😀", 16384)
	result, err := Convert(atLimit, Plaintext)
	if err != nil || result.Text != atLimit {
		t.Fatalf("conversion at 32768 UTF-16 units failed: %v", err)
	}
	if _, err := Convert(atLimit+"x", Plaintext); !errors.Is(err, ErrLimit) {
		t.Fatalf("at 32769 UTF-16 units got %v, want ErrLimit", err)
	}
}

func FuzzConvert(f *testing.F) {
	for _, s := range []string{"Hi 😀", "## A", "[link](/a)", "|a|b|", "- one\n  - two"} {
		f.Add(s)
	}
	f.Fuzz(func(t *testing.T, s string) {
		r, e := Convert(s, Plaintext)
		if e == nil && !utf8.ValidString(r.Text) {
			t.Fatal("invalid output encoding")
		}
		html, err := Convert(s, HTML)
		if err == nil {
			if html.HTML == nil || !utf8.ValidString(*html.HTML) {
				t.Fatal("invalid HTML output encoding")
			}
			if _, e := parseDocument(s, Options{}); e != nil {
				t.Fatalf("failed to project generated HTML: %v", e)
			}
		}
		for _, target := range []string{"whatsapp", "viber", "threema", "teams", "google-chat", "telegram", "slack", "discord"} {
			batch, err := ToMessages(s, Target(target))
			if err != nil {
				continue
			}
			if _, e := json.Marshal(batch); e != nil {
				t.Fatalf("%s payload: %v", target, e)
			}
			if target == "telegram" {
				for _, msg := range batch.Messages {
					body := msg.(TelegramBody)
					size := units(body.Text)
					if size > 4096 || len(body.Entities) > 100 {
						t.Fatal("Telegram output exceeds limits")
					}
					for _, entity := range body.Entities {
						if entity.Offset < 0 || entity.Length <= 0 || entity.Offset+entity.Length > size {
							t.Fatal("Telegram entity is outside its message")
						}
					}
				}
			}
			if target == "discord" {
				for _, msg := range batch.Messages {
					content := msg.(DiscordBody).Content
					if units(content) > 2000 {
						t.Fatal("Discord output exceeds limit")
					}
				}
			}
		}

	})
}
func TestMessages(t *testing.T) {
	b := readRepositoryFixture(t, "spec/messages.json")
	var fs []struct {
		Name, Input, Target string
		Messages            []any
		Warnings            []string
	}
	if e := json.Unmarshal(b, &fs); e != nil {
		t.Fatal(e)
	}
	for _, f := range fs {
		t.Run(f.Name, func(t *testing.T) {
			actual, e := ToMessages(f.Input, Target(f.Target))
			if e != nil {
				t.Fatal(e)
			}
			a, err := json.Marshal(actual.Messages)
			if err != nil {
				t.Fatal(err)
			}
			var normalized []any
			if err := json.Unmarshal(a, &normalized); err != nil {
				t.Fatal(err)
			}
			if !reflect.DeepEqual(normalized, f.Messages) || !slices.Equal(codes(actual.Diagnostics), f.Warnings) {
				t.Fatalf("messages %s, warnings %v; want %v %v", a, actual.Diagnostics, f.Messages, f.Warnings)
			}
		})
	}
}
func TestProfiles(t *testing.T) {
	b := readRepositoryFixture(t, "spec/profiles.json")
	var fs []struct {
		Name, Input, Target, Mode, Policy, Text, Error string
		Options                                        Options
		HasTable                                       bool
		HTML                                           *string
		Warnings                                       []string
	}
	if e := json.Unmarshal(b, &fs); e != nil {
		t.Fatal(e)
	}
	for _, f := range fs {
		t.Run(f.Name, func(t *testing.T) {
			f.Options.Policy = Policy(f.Policy)
			r, e := ConvertWith(f.Input, Target(f.Target), f.Options)
			if f.Error != "" {
				if !errors.Is(e, map[string]error{"LOSS": ErrLoss, "UNKNOWN_TARGET": ErrUnknownTarget}[f.Error]) {
					t.Fatalf("expected %s, got %v", f.Error, e)
				}
				return
			}
			if e != nil {
				t.Fatal(e)
			}
			if r.HasTable != f.HasTable || r.Text != f.Text || !slices.Equal(codes(r.Diagnostics), f.Warnings) || (r.HTML == nil) != (f.HTML == nil) || r.HTML != nil && *r.HTML != *f.HTML {
				t.Fatalf("unexpected %+v", r)
			}
		})
	}
}
func BenchmarkConvert(b *testing.B) {
	data := readRepositoryFixture(b, "benchmarks/workloads.json")
	var cases []struct {
		Name, Block string
		Repeat      int
	}
	if err := json.Unmarshal(data, &cases); err != nil {
		b.Fatal(err)
	}
	for _, c := range cases {
		input := strings.Repeat(c.Block, c.Repeat)
		b.Run(c.Name, func(b *testing.B) {
			b.ReportAllocs()
			b.SetBytes(int64(len(input)))
			for i := 0; i < b.N; i++ {
				if _, e := Convert(input, Email); e != nil {
					b.Fatal(e)
				}
			}
		})
	}
}
func TestParallelConversions(t *testing.T) {
	for _, target := range []string{"telegram", "slack", "discord"} {
		t.Run(target, func(t *testing.T) {
			t.Parallel()
			s := "😀 **Ready**"
			for i := 0; i < 10; i++ {
				if _, err := ToMessages(s, Target(target)); err != nil {
					t.Fatal(err)
				}
			}
		})
	}
}
func TestTelegramSplit(t *testing.T) {
	s := strings.Repeat("😀", 3000)
	b, e := ToMessages("**"+s+"**", "telegram")
	if e != nil {
		t.Fatal(e)
	}
	var collected strings.Builder
	for _, msg := range b.Messages {
		m := msg.(TelegramBody)
		collected.WriteString(m.Text)
		if units(m.Text) > 4096 || len(m.Entities) != 1 || m.Entities[0].Offset != 0 || m.Entities[0].Length != units(m.Text) {
			t.Fatal("invalid chunk")
		}
	}
	if collected.String() != s {
		t.Fatal("text changed")
	}
}
func TestMobileTableBodyLimit(t *testing.T) {
	// The labels, bullet, separator and empty-cell marker take 12 UTF-16 units.
	start := "| A | B |\n|---|---|\n| " + strings.Repeat("😀", 2042)
	if _, err := ToMessages(start+" | |", WhatsApp); err != nil {
		t.Fatal(err)
	}
	if _, err := ToMessages(start+"x | |", WhatsApp); !errors.Is(err, ErrLimit) {
		t.Fatalf("expected limit, got %v", err)
	}
}

func TestAPIBodyLimits(t *testing.T) {
	for _, c := range []struct {
		s, target string
		n         int
	}{{"😀", "threema", 876}, {"a", "whatsapp", 4097}, {"x", "viber", 7001}, {"a", "google-chat", 32100}, {"a", "teams", 24100}} {
		if _, e := ToMessages(strings.Repeat(c.s, c.n), Target(c.target)); !errors.Is(e, ErrLimit) {
			t.Fatalf("%s: %v", c.target, e)
		}
	}
}

func TestDecimalReferenceLeadingZeroes(t *testing.T) {
	result, err := Convert("&#0000065; [page](https://example.org/&#0000065;)", Plaintext)
	if err != nil || result.Text != "A page (https://example.org/A)" {
		t.Fatalf("unexpected conversion: %q, %v", result.Text, err)
	}
}

func TestNumericReferencesUsePortableScalars(t *testing.T) {
	result, err := Convert("&#12;&#127;&#128;&#xFDD0;&#x1FFFE;&#xD800;&#x110000;", Plaintext)
	if err != nil || result.Text != strings.Repeat("�", 7) {
		t.Fatalf("unexpected numeric reference result %q, %v", result.Text, err)
	}
	if _, err = parseDocument("&#12;&#127;&#128;", Options{}); err != nil {
		t.Fatalf("numeric references must produce a valid semantic document: %v", err)
	}
}

func TestDiscordURLStopsAtUnicodeSpace(t *testing.T) {
	batch, err := ToMessages("https://example.org/a_b\u00a0End.", "discord")
	if err != nil {
		t.Fatal(err)
	}
	got := batch.Messages[0].(DiscordBody).Content
	if got != "https://example.org/a_b\u00a0End\\." {
		t.Fatalf("unexpected Discord content: %q", got)
	}
}

func TestLinkAuthorityUsesASCII(t *testing.T) {
	for _, href := range []string{"httpſ://example.org/path"} {
		got, err := Convert("[Page]("+href+")", Plaintext)
		if err != nil || got.Text != "Page" || !slices.Contains(codes(got.Diagnostics), "LINK_OMITTED") {
			t.Fatalf("non-ASCII authority or scheme accepted: %q, %v", got.Text, err)
		}
	}
}

func TestReviewStructureAndInputNormalization(t *testing.T) {
	footnote := "Ref[^a].\n\n[^a]: one\n\n    two"
	batch, err := ToMessages(footnote, "telegram")
	if err != nil || len(batch.Messages) != 1 {
		t.Fatalf("footnote: %v, %v", batch, err)
	}
	if got := batch.Messages[0].(TelegramBody).Text; got != "Ref[1].\n\n[1] one\n\ntwo" {
		t.Errorf("footnote text %q", got)
	}
	for _, target := range []string{"telegram", "discord"} {
		for _, md := range []string{"> **quote**", "- parent\n  - child"} {
			b, err := ToMessages(md, Target(target))
			if err != nil || !slices.Equal(codes(b.Diagnostics), []string{"FORMAT_AS_TEXT"}) {
				t.Errorf("%s %q: warnings %q, %v", target, md, codes(b.Diagnostics), err)
			}
			if _, err := ToMessagesWith(md, Target(target), Options{Policy: Strict}); !errors.Is(err, ErrLoss) {
				t.Errorf("%s %q strict: %v", target, md, err)
			}
		}
	}
	for _, md := range []string{"<pre>\nvalue\n</pre>", "<!--\ncomment\n-->"} {
		got, err := Convert(md, Plaintext)
		if err != nil || got.Text != md {
			t.Errorf("multiline HTML: %q, %v", got.Text, err)
		}
	}
	for _, md := range []string{"\ufeff# Title", "# Title"} {
		got, err := Convert(md, WhatsApp)
		if err != nil || got.Text != "*Title*" {
			t.Errorf("BOM heading: %q, %v", got.Text, err)
		}
	}
	doc, err := parseDocument("A&#13;B", Options{})
	if err != nil || *doc.Root.Children[0].Children[0].Text != "A\nB" {
		t.Errorf("carriage return in IR: %+v, %v", doc, err)
	}
	input := "|" + strings.Repeat("h", 340) + "|\r\n|---|\r\n" + strings.Repeat("|x|\r\n", 64)
	if _, err := Convert(input, Plaintext); err != nil {
		t.Errorf("CRLF input budget: %v", err)
	}
}

func TestDiscordValidURLRunsAndAngleMarkers(t *testing.T) {
	for _, tc := range []struct{ input, want string }{
		{"[page](https://example.org)", `page \(https://example.org\)`},
		{"https://example.org/a__b", "<https://example.org/a__b>"},
		{"https:///a_b", `https:///a\_b`},
		{"<t:123>", `\<t:123\>`},
		{"[page](https://example.org/a\uFEFFb)", "page"},
	} {
		got, err := ToMessages(tc.input, "discord")
		if err != nil || len(got.Messages) != 1 {
			t.Errorf("%q: %v, %v", tc.input, got, err)
			continue
		}
		if content := got.Messages[0].(DiscordBody).Content; content != tc.want {
			t.Errorf("%q: got %q, want %q", tc.input, content, tc.want)
		}
	}
}

func TestReviewedOutput(t *testing.T) {
	for _, test := range []struct{ input, text string }{
		{"Ref[^a].\n\n[^a]: one\n\n    - two", "Ref[1].\n\n[1] one\n\n- two"},
		{"<!-- one -->\n\n<!-- two -->", "<!-- one -->\n\n<!-- two -->"},
		{"A&#13;B", "A\nB"},
	} {
		b, err := ToMessages(test.input, "telegram")
		if err != nil || len(b.Messages) != 1 || b.Messages[0].(TelegramBody).Text != test.text {
			t.Errorf("unexpected rendering for %q: %+v, %v", test.input, b, err)
		}
	}
	draft, err := ConvertWith("Ref[^a].\n\n[^a]: one\n\n    - two", Plaintext, Options{Policy: Compact})
	if err != nil || draft.Text != "Ref[1].\n[1] one\n- two" {
		t.Errorf("footnote ends in invisible backlink: %q, %v", draft.Text, err)
	}
	b, err := ToMessages("[`x`](https://example.org)", "telegram")
	if err != nil || !slices.Equal(codes(b.Diagnostics), []string{"ENTITY_SIMPLIFIED"}) || !slices.Equal(b.Messages[0].(TelegramBody).Entities, []Entity{{Type: "text_link", Offset: 0, Length: 1, URL: "https://example.org"}}) {
		t.Errorf("linked code label: %+v, %v", b, err)
	}
	if _, err := Convert(strings.Repeat("x", 32768)+"\x00", Plaintext); !errors.Is(err, ErrLimit) {
		t.Errorf("oversized text: %v", err)
	}
	if b, err := ToMessages(">", "slack"); err != nil || !slices.Contains(codes(b.Diagnostics), "FORMAT_AS_TEXT") {
		t.Errorf("empty quote %+v, %v", b, err)
	}
	for _, s := range []string{"\u0085", "\ufeff\ufeff"} {
		b, err := ToMessages(s, "discord")
		if err != nil || len(b.Messages) != 0 || !slices.Contains(codes(b.Diagnostics), "EMPTY_MESSAGE") {
			t.Errorf("blank input %+v, %v", b, err)
		}
	}
}

func TestPublicOptionsAndErrors(t *testing.T) {
	text := strings.Repeat("x", 64000)
	if got, err := ConvertWith(text, Plaintext, Options{MaxInputLength: 64000}); err != nil || got.Text != text {
		t.Fatalf("expanded input budget: %v", err)
	}
	for _, tc := range []struct {
		name string
		run  func() error
		want error
	}{
		{"default budget", func() error { _, e := Convert(text, Plaintext); return e }, ErrLimit},
		{"UTF-16 budget", func() error { _, e := ConvertWith("😀", WhatsApp, Options{MaxInputLength: 1}); return e }, ErrLimit},
		{"maximum budget", func() error { _, e := ToMessagesWith("a", Slack, Options{MaxInputLength: 131073}); return e }, ErrInvalidInput},
		{"strict", func() error { _, e := ConvertWith("**a**", Plaintext, Options{Policy: Strict}); return e }, ErrLoss},
		{"unknown draft", func() error { _, e := Convert("a", "other"); return e }, ErrUnknownTarget},
		{"unknown API", func() error { _, e := ToMessages("a", Email); return e }, ErrUnknownTarget},
		{"unknown policy", func() error { _, e := ConvertWith("a", Plaintext, Options{Policy: "other"}); return e }, ErrInvalidInput},
	} {
		t.Run(tc.name, func(t *testing.T) {
			if err := tc.run(); !errors.Is(err, tc.want) {
				t.Fatalf("got %v, want %v", err, tc.want)
			}
		})
	}
}

func TestInternationalDestination(t *testing.T) {
	for _, tc := range []struct{ input, want string }{
		{"https://müller.de:123/docs?q=ß", "https://xn--mller-kva.de:123/docs?q=ß"},
		{"HTTP://faß.de/a", "HTTP://xn--fa-hia.de/a"},
		{"https://K.example", "https://k.example"},
		{"https://mül\ufeffler.de", ""},
		{"https://bad@exämple.org", ""},
		{"https://😀.de", ""},
		{"https://müller。de", ""},
		{"https://" + strings.Repeat("ä", 64) + ".de", ""},
		{"https://müller.de:invalid", ""},
	} {
		d, err := parseDocument("[Link]("+tc.input+")", Options{})
		if err != nil {
			t.Fatal(err)
		}
		if got := d.Root.Children[0].Children[0].URL; got != tc.want {
			t.Errorf("input %q got %q want %q", tc.input, got, tc.want)
		}
	}
}

func TestSlackNativeStructures(t *testing.T) {
	input := "3. first\n   - child\n4. last\n\n> **quote**\n\n```\ncode\n```"
	got, err := ToMessagesWith(input, Slack, Options{Policy: Strict})
	if err != nil || len(got.Messages) != 1 {
		t.Fatalf("native output: %+v %v", got, err)
	}
	blocks := got.Messages[0].(SlackBody).Blocks[0].Elements
	if len(blocks) != 5 || blocks[0].Offset != 2 || blocks[1].Indent != 1 || blocks[2].Offset != 3 || blocks[3].Type != "rich_text_quote" || blocks[4].Type != "rich_text_preformatted" || blocks[4].Elements[0].Style != nil {
		t.Fatalf("unexpected Slack blocks %+v", blocks)
	}
	if got, err := ToMessagesWith("> "+strings.Repeat("a", 3001), Slack, Options{Policy: Strict}); err != nil || len(got.Messages) != 2 {
		t.Fatalf("oversized quote: %v", err)
	}
}

func TestSemanticNodesAndHTMLBudgetMatch(t *testing.T) {
	input := "2. A &amp; B\n3. [docs](https://example.org/?a=1&b=2)\n\n> one  \ntwo\n\n---\n\n| X | Y |\n|---|---|\n| 😀 | `<` |"
	for _, target := range []Target{HTML, Slack, Plaintext} {
		value, _, err := renderDocument(input, target, Options{})
		if err != nil {
			t.Fatal(err)
		}
		var b strings.Builder
		writeHTML(&b, value.nodes)
		if actual := units(b.String()); actual != value.htmlUnits {
			t.Errorf("%s: serialized %d units, accounted for %d", target, actual, value.htmlUnits)
		}
	}
	doc, err := parseDocument(input, Options{})
	if err != nil {
		t.Fatal(err)
	}
	list := doc.Root.Children[0]
	if list.Kind != "ol" || list.Start == nil || *list.Start != 2 || *list.Children[0].Children[0].Text != "A & B" || list.Children[1].Children[0].URL != "https://example.org/?a=1&b=2" {
		t.Fatalf("unexpected ordered list: %#v", list)
	}
}

func TestSlackMixedBlocksAndLongMessages(t *testing.T) {
	batch, err := ToMessages("- a\n- b\n\n| x | y |\n|---|---|\n| 1 | 2 |", Slack)
	if err != nil {
		t.Fatal(err)
	}
	blocks := batch.Messages[0].(SlackBody).Blocks[0].Elements
	if len(blocks) != 2 || blocks[0].Type != "rich_text_list" || blocks[1].Type != "rich_text_section" || !slices.Equal(codes(batch.Diagnostics), []string{"TABLE_AS_ROWS"}) {
		t.Fatalf("mixed list/table: %+v %+v", blocks, batch.Diagnostics)
	}
	batch, err = ToMessagesWith("- a\n- b\n\n"+strings.Repeat("😀", 2000), Slack, Options{Policy: Strict})
	if err != nil || len(batch.Messages) != 2 || batch.Messages[0].(SlackBody).Blocks[0].Elements[0].Type != "rich_text_list" {
		t.Fatalf("long mixed draft: %v %+v", err, batch.Diagnostics)
	}
}

func TestReadableIDNAndNumericEmphasis(t *testing.T) {
	for _, tc := range []struct {
		md     string
		target Target
		want   string
	}{
		{"[Müller](https://müller.de)", Plaintext, "Müller (https://müller.de)"},
		{"[Mixed](https://рay.de)", Plaintext, "Mixed (https://xn--ay-kmc.de)"},
		{"2*3*4", WhatsApp, "2*3*4"},
		{"see *34* please", WhatsApp, "see _34_ please"},
	} {
		got, err := Convert(tc.md, tc.target)
		if err != nil || got.Text != tc.want {
			t.Errorf("%q: got %q (%v), want %q", tc.md, got.Text, err, tc.want)
		}
	}
}

func TestSlackSplitsOrderedListAtItemBoundaries(t *testing.T) {
	x := strings.Repeat("a", 1700)
	batch, err := ToMessagesWith("3. "+x+"\n4. "+x, Slack, Options{Policy: Strict})
	if err != nil || len(batch.Messages) != 2 {
		t.Fatalf("ordered list split: %v", err)
	}
	for i, message := range batch.Messages {
		body := message.(SlackBody)
		want := fmt.Sprintf("%d. %s (%d/2)", i+3, x, i+1)
		if body.Text != want || body.Mrkdwn {
			t.Errorf("body %d: incorrect plain-text fallback", i+1)
		}
		list := body.Blocks[0].Elements[0]
		if list.Type != "rich_text_list" || list.Offset != 2+i || len(list.Elements) != 1 || list.Elements[0].Elements[0].Text != x {
			t.Fatalf("body %d lost its list numbering or text", i)
		}
	}
}

func TestSlackSplitsOnlyOversizedItemAsText(t *testing.T) {
	md := "1. one\n2. " + strings.Repeat("x", 3100) + "\n3. last"
	batch, err := ToMessages(md, Slack)
	if err != nil || len(batch.Messages) != 2 || !slices.Equal(codes(batch.Diagnostics), []string{"FORMAT_AS_TEXT"}) {
		t.Fatalf("oversized item: %v, diagnostics %v", err, batch.Diagnostics)
	}
	first := batch.Messages[0].(SlackBody).Blocks[0].Elements
	last := batch.Messages[1].(SlackBody).Blocks[0].Elements
	if len(first) != 2 || len(last) != 2 || first[0].Type != "rich_text_list" || last[1].Type != "rich_text_list" || last[1].Offset != 2 {
		t.Fatal("representable items lost their list numbering")
	}
	if first[1].Type != "rich_text_section" || last[0].Type != "rich_text_section" ||
		first[1].Elements[0].Text+last[0].Elements[0].Text != "2. "+strings.Repeat("x", 3100) {
		t.Fatal("oversized item lost content or type")
	}
}

func TestSlackPacksStyledSectionsAtScalarBoundaries(t *testing.T) {
	for _, length := range []int{2995, 2996, 2997} {
		prefix := strings.Repeat("a", length)
		emoji := strings.Repeat("😀", 1501)
		batch, err := ToMessagesWith(prefix+"\n\n**"+emoji+"**\n\ntail", Slack, Options{Policy: Strict})
		if err != nil {
			t.Fatal(err)
		}
		var formatted strings.Builder
		for _, message := range batch.Messages {
			body := message.(SlackBody)
			for _, el := range body.Blocks[0].Elements {
				for _, span := range el.Elements {
					if style, ok := span.Style.(SlackTextStyle); ok && style["bold"] {
						formatted.WriteString(span.Text)
					}
				}
			}
		}
		if formatted.String() != emoji {
			t.Fatalf("lost styled scalars with %d-unit prefix", length)
		}
		want := 1
		if length <= 2996 {
			want = 2
		}
		first := batch.Messages[0].(SlackBody)
		last := batch.Messages[len(batch.Messages)-1].(SlackBody)
		if len(first.Blocks[0].Elements) != want || strings.Contains(last.Text, "😀\n\ntail") != (length == 2997) {
			t.Fatalf("wrong occupied boundaries with %d-unit prefix", length)
		}
	}
}

func TestSlackPacksLongListAroundAdjacentSections(t *testing.T) {
	item := strings.Repeat("a", 1495)
	batch, err := ToMessagesWith("intro\n\n1. "+item+"\n2. "+item+"\n3. end\n\nnext", Slack, Options{Policy: Strict})
	if err != nil || len(batch.Messages) != 2 {
		t.Fatalf("native list packing: %v / %d", err, len(batch.Messages))
	}
	first := batch.Messages[0].(SlackBody)
	last := batch.Messages[1].(SlackBody)
	if first.Text != "intro\n\n1. "+item+" (1/2)" || last.Text != "2. "+item+"\n3. end\n\nnext (2/2)" ||
		last.Blocks[0].Elements[0].Offset != 1 {
		t.Fatal("list numbering or adjacent sections lost")
	}
}

func TestDiscordSendsASCIIInternationalDestination(t *testing.T) {
	batch, err := ToMessages("[Müller](https://müller.de/a)", Discord)
	if err != nil {
		t.Fatal(err)
	}
	got := batch.Messages[0].(DiscordBody).Content
	if !strings.Contains(got, "https://xn--mller-kva.de/a") {
		t.Fatalf("Discord content %q omits canonical link", got)
	}
}

func TestDiscordSplitsAfterCanonicalizingDestinations(t *testing.T) {
	href := "https://" + strings.Repeat("é.", 20) + "é"
	valid := strings.TrimSpace(strings.Repeat("[x]("+href+") ", 15))
	// A truncated prefix of an invalid destination can look valid on its own.
	invalid := strings.Repeat(".", 900) + " https://" + strings.Repeat("é.", 22) + "é/" + strings.Repeat("x", 150) + "%zz"
	for _, input := range []string{valid, invalid} {
		batch, err := ToMessages(input, Discord)
		if err != nil {
			t.Fatal(err)
		}
		for _, m := range batch.Messages {
			if got := units(m.(DiscordBody).Content); got > 2000 {
				t.Fatalf("Discord message has %d UTF-16 units after URL canonicalization", got)
			}
		}
	}
}

func TestSlackEscapesFallbackAndPreservesBlocks(t *testing.T) {
	input := "`<!channel> & <@U123>`"
	got, err := ToMessages(input, Slack)
	if err != nil {
		t.Fatal(err)
	}
	body := got.Messages[0].(SlackBody)
	if body.Text != "&lt;!channel&gt; &amp; &lt;@U123&gt;" || body.Mrkdwn {
		t.Fatalf("fallback: %q", body.Text)
	}
	if blockText := body.Blocks[0].Elements[0].Elements[0].Text; blockText != "<!channel> & <@U123>" {
		t.Fatalf("block: %q", blockText)
	}
}

func TestSlackEscapedFallbackBudget(t *testing.T) {
	const ampCount = 779
	amps := strings.Repeat("&", ampCount)
	escaped := strings.Repeat("&amp;", ampCount)
	for _, tc := range []struct{ tail, want string }{
		{"😀abc", "😀abc"}, // 3895 + 5 UTF-16 units exactly fits.
		{"😀abcd", "😀abc…"},
		{"aaaa😀", "aaaa…"}, // A supplementary scalar needs two units.
		{"a&", "a…"},       // An escape must fit in full.
	} {
		got, err := ToMessages("`"+amps+tc.tail+"`", Slack)
		if err != nil {
			t.Fatal(err)
		}
		body := got.Messages[0].(SlackBody)
		if body.Text != escaped+tc.want {
			t.Errorf("wrong fallback suffix for %q", tc.tail)
		}
	}
}
