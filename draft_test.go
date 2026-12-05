package mdto

import (
	"errors"
	"reflect"
	"slices"
	"strings"
	"testing"
	"unicode/utf8"
)

var aiDraft = Options{AIDraft: true}

// Synthetic receipt-style inputs; no production data.
func TestAIDraftConversions(t *testing.T) {
	cases := []struct {
		name, input string
		target      Target
		opts        Options
		text        string
		html        string // checked when non-empty
		warnings    []string
		hasTable    bool
	}{
		{name: "inline math", input: "Area $x^2$ and $x \\to y \\approx 2$", target: Plaintext, opts: aiDraft, text: "Area x² and x → y ≈ 2"},
		{name: "paren and bracket math", input: `Sum \(a_1 + b^{n+1}\) is \[x \approx 2\]`, target: Plaintext, opts: aiDraft, text: "Sum a₁ + bⁿ⁺¹ is x ≈ 2"},
		{name: "multi-line display math", input: "$$\nx^2\n$$", target: Plaintext, opts: aiDraft, text: "x²"},
		{name: "German decimal comma", input: `\(e \approx 2{,}71828\)`, target: WhatsApp, opts: aiDraft, text: "e ≈ 2,71828"},
		{name: "floor", input: `$\lfloor n/e \rfloor$`, target: WhatsApp, opts: aiDraft, text: "⌊n/e⌋"},
		{name: "optimal stopping probability", input: `$$P(k) = \frac{k}{n} \sum_{i=k}^{n-1} \frac{1}{i} \xrightarrow{n \to \infty} \frac{1}{e} \approx 36{,}79\,\%$$`, target: WhatsApp, opts: aiDraft, text: "P(k) = (k/n) ∑ᵢ₌ₖⁿ⁻¹ (1/i) —[n → ∞]→ (1/e) ≈ 36,79 %"},
		{name: "unknown formula keeps source", input: "Total \\(\\frac{a+b}{c}\\) due", target: Plaintext, opts: aiDraft, text: "Total \\(\\frac{a+b}{c}\\) due"},
		{name: "quoted unknown display math", input: "> $$\n> \\frac{a+b}{c}\n> $$", target: Plaintext, opts: aiDraft, text: "> $$\n> \\frac{a+b}{c}\n> $$", warnings: []string{"FORMAT_AS_TEXT"}},
		{name: "currency stays", input: "Coffee $5 and tea $10", target: Plaintext, opts: aiDraft, text: "Coffee $5 and tea $10"},
		{name: "currency amount pair", input: "Paid $5$ cash", target: Plaintext, opts: aiDraft, text: "Paid $5$ cash"},
		{name: "prose words are ambiguous", input: "$5 and 10$", target: Plaintext, opts: aiDraft, text: "$5 and 10$"},
		{name: "braces stay literal", input: "Use {x} and $\\{a\\}$", target: Plaintext, opts: aiDraft, text: "Use {x} and $\\{a\\}$"},
		{name: "math in bare URL", input: "Visit https://shop.example/$x$ now", target: Plaintext, opts: aiDraft, text: "Visit https://shop.example/$x$ now"},
		{name: "math with code is not math", input: "$a `b` c$", target: WhatsApp, opts: aiDraft, text: "$a `b` c$"},
		{name: "code keeps math", input: "`$x^2$`", target: WhatsApp, opts: aiDraft, text: "`$x^2$`"},
		{name: "digit multiplication", input: "Qty 2*3*4", target: Email, opts: aiDraft, text: "Qty 2*3*4", html: "<p>Qty 2*3*4</p>"},
		{name: "source marker", input: "Fact【4:0†receipt.pdf】 and `【1†x】`", target: WhatsApp, opts: aiDraft, text: "Fact[4] and `【1†x】`"},
		{name: "footnote stays", input: "Total[^1].\n\n[^1]: Incl. VAT.", target: Plaintext, opts: aiDraft, text: "Total[1].\n\n[1] Incl. VAT."},
		{name: "inline code with backticks", input: "Use ``a`b`` here", target: WhatsApp, opts: aiDraft, text: "Use ```a`b``` here"},
		{name: "inline code edge backtick", input: "Use `` `a` `` here", target: WhatsApp, opts: aiDraft, text: "Use `a` here", warnings: []string{"FORMAT_AS_TEXT"}},
		{name: "block code fence", input: "```\nlet a = `x`;\n```", target: GoogleChat, opts: aiDraft, text: "```\nlet a = `x`;\n```"},
		{name: "block code with triple fence", input: "````\n```\ninner\n```\n````", target: WhatsApp, opts: aiDraft, text: "    ```\n    inner\n    ```", warnings: []string{"FORMAT_AS_TEXT"}},
		{name: "heading with strong", input: "## **Total:** 5 EUR", target: WhatsApp, opts: aiDraft, text: "*Total:* 5 EUR", warnings: []string{"FORMAT_AS_TEXT"}},
		{name: "explicit link tracking", input: "[Receipt](https://shop.example/r?utm_source=ai&id=7&utm_medium=x#p)", target: Plaintext, opts: aiDraft, text: "Receipt (https://shop.example/r?id=7#p)"},
		{name: "autolink tracking", input: "<https://shop.example/r?utm_campaign=a>", target: HTML, opts: aiDraft, text: "https://shop.example/r", html: `<p><a href="https://shop.example/r">https://shop.example/r</a></p>`},
		{name: "signed URL kept", input: "Get https://bucket.example/f?X-Amz-Signature=ab&utm_source=x now", target: Plaintext, opts: aiDraft, text: "Get https://bucket.example/f?X-Amz-Signature=ab&utm_source=x now"},
		{name: "unrecognized query kept", input: "Get https://shop.example/f?a=1;utm_source=x now", target: Plaintext, opts: aiDraft, text: "Get https://shop.example/f?a=1;utm_source=x now"},
		{name: "bare URL punctuation", input: "Read (see https://shop.example/a_b?utm_medium=x&q=1).", target: Plaintext, opts: aiDraft, text: "Read (see https://shop.example/a_b?q=1)."},
		{name: "email bare URL link", input: "Read https://shop.example/a?utm_source=x, then pay.", target: Email, opts: aiDraft, text: "Read https://shop.example/a, then pay.", html: `<p>Read <a href="https://shop.example/a">https://shop.example/a</a>, then pay.</p>`},
		{name: "unsafe href untouched", input: "[x](javascript:alert(1)?utm_source=a)", target: Plaintext, opts: aiDraft, text: "x", warnings: []string{"LINK_OMITTED"}},
		{name: "raw HTML untouched", input: `<a href="https://shop.example/?utm_source=a">x</a>`, target: Plaintext, opts: aiDraft, text: `<a href="https://shop.example/?utm_source=a">x</a>`, warnings: []string{"RAW_HTML_LITERAL"}},
		{name: "code URL untouched", input: "`https://shop.example/?utm_source=a`", target: Telegram, opts: aiDraft, text: "`https://shop.example/?utm_source=a`"},
		{name: "redundant link parentheses", input: "See ([docs](https://shop.example)).", target: Plaintext, opts: aiDraft, text: "See docs (https://shop.example)."},
		{name: "real grouping kept", input: "See (the [docs](https://shop.example) here).", target: Plaintext, opts: aiDraft, text: "See (the docs (https://shop.example) here)."},
		{name: "symbols after a Unicode word are not math", input: "é$x$", target: Plaintext, opts: aiDraft, text: "é$x$"},
		{name: "currency in non-English prose", input: "$5 für 10$", target: Plaintext, opts: aiDraft, text: "$5 für 10$"},
		{name: "CRLF table", input: "| A | B |\r\n|--|--|\r\n| 1 | 2 |", target: Plaintext, opts: aiDraft, text: "A: 1\nB: 2", hasTable: true, warnings: []string{"TABLE_AS_ROWS"}},
		{name: "authored numbers", input: "3. Bread\n7. Milk", target: Plaintext, opts: aiDraft, text: "3. Bread\n7. Milk"},
		{name: "nested quotes", input: "> Order\n>\n> > Item", target: Plaintext, opts: aiDraft, text: "> Order\n> \n> > Item", warnings: []string{"FORMAT_AS_TEXT"}},
		{name: "callout", input: "> [!NOTE]\n> Keep the receipt.", target: Plaintext, opts: aiDraft, text: "> Note: Keep the receipt.", warnings: []string{"FORMAT_AS_TEXT"}},
		{name: "inline callout", input: "> [!warning] Total changed.", target: WhatsApp, opts: aiDraft, text: "> Warning: Total changed."},
		{name: "footnote label in paragraph", input: "Total[^1].\n\n[^1]: Incl. VAT.", target: Email, opts: aiDraft, text: "Total[1].\n\n[1] Incl. VAT.", html: "<p>Total[1].</p><div><p>[1] Incl. VAT.</p></div>"},
		{name: "email table styles", input: "| Item | Price |\n|:-|-:|\n| Tea | 2 |", target: Email, opts: aiDraft, hasTable: true, text: "Item: Tea\nPrice: 2",
			html: `<table style="border-collapse:collapse"><thead><tr><th style="border:1px solid #d0d7de;padding:6px 10px;text-align:left">Item</th><th style="border:1px solid #d0d7de;padding:6px 10px;text-align:right">Price</th></tr></thead><tbody><tr><td style="border:1px solid #d0d7de;padding:6px 10px;text-align:left">Tea</td><td style="border:1px solid #d0d7de;padding:6px 10px;text-align:right">2</td></tr></tbody></table>`},
		{name: "header-only table", input: "| Item | Price |\n|---|---|", target: WhatsApp, opts: aiDraft, hasTable: true, text: "Item: —\nPrice: —", warnings: []string{"TABLE_AS_ROWS"}},
		{name: "malformed table verbatim", input: "| Item | Price |\n|---|---|\n| Tea |\n| Tea | 2 | 3 |", target: Plaintext, opts: aiDraft, text: "| Item | Price |\n|---|---|\n| Tea |\n| Tea | 2 | 3 |"},
		{name: "cards without AI", input: "| Item | Price |\n|---|---|\n| Tea | |", target: HTML, opts: Options{TableMode: TableCards}, hasTable: true, text: "Item: Tea\nPrice: —", html: "<p>Item: Tea<br>Price: —</p>", warnings: []string{"TABLE_AS_ROWS"}},
		{name: "code table HTML", input: "| Item | Price |\n|---|---|\n| Tea | |", target: HTML, opts: Options{TableMode: TableCode}, hasTable: true, text: "Item | Price\nTea | —", html: "<pre><code>Item | Price\nTea | —</code></pre>", warnings: []string{"TABLE_AS_ROWS"}},
		{name: "code table chat", input: "| Item | Note |\n|---|---|\n| **Tea** | a\\|b |", target: WhatsApp, opts: Options{TableMode: TableCode}, hasTable: true, text: "```\nItem | Note\nTea | a\\|b\n```", warnings: []string{"FORMAT_AS_TEXT", "TABLE_AS_ROWS"}},
		{name: "code table plain", input: "| A | B |\n|---|---|\n| 1 | 2 |", target: Plaintext, opts: Options{TableMode: TableCode}, hasTable: true, text: "A | B\n1 | 2", warnings: []string{"FORMAT_AS_TEXT", "TABLE_AS_ROWS"}},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			r, err := ConvertWith(c.input, c.target, c.opts)
			if err != nil {
				t.Fatal(err)
			}
			warnings := codes(r.Diagnostics)
			if c.warnings == nil {
				c.warnings = []string{}
			}
			if r.Text != c.text || !slices.Equal(warnings, c.warnings) || r.HasTable != c.hasTable {
				t.Fatalf("text=%q warnings=%v hasTable=%v", r.Text, warnings, r.HasTable)
			}
			if c.html != "" && (r.HTML == nil || *r.HTML != c.html) {
				t.Fatalf("html=%v", *r.HTML)
			}
		})
	}
}

func TestDraftOptionsAreOptIn(t *testing.T) {
	inputs := []string{
		"Area $x^2$ 2*3*4 【4†s】 [a](https://shop.example/?utm_source=x)",
		"3. a\n7. b\n\n> [!NOTE]\n> x\n\n| A | B |\n|---|---|\n| 1 |",
		"```\na`b\n```\n\n## **Bold** x\n\nSee ([d](https://shop.example)).",
	}
	for _, input := range inputs {
		for _, target := range []Target{Plaintext, Email, WhatsApp, Telegram} {
			base, err := Convert(input, target)
			if err != nil {
				t.Fatal(err)
			}
			explicit, err := ConvertWith(input, target, Options{TableMode: TableAuto})
			if err != nil || !reflect.DeepEqual(base, explicit) || base.HasTable {
				t.Fatalf("explicit auto differs for %q on %s: %+v", input, target, explicit)
			}
		}
		if _, err := parseDocument(input, Options{}); err != nil {
			t.Fatal(err)
		}
	}
}

func TestBodyAPIsRejectDraftOptions(t *testing.T) {
	for _, opts := range []Options{{AIDraft: true}, {TableMode: TableCards}, {TableMode: TableCode}} {
		if _, err := ToMessagesWith("x", Telegram, opts); !errors.Is(err, ErrInvalidInput) {
			t.Fatalf("%+v: got %v", opts, err)
		}
	}
	if _, err := ToMessagesWith("x", Telegram, Options{TableMode: TableAuto}); err != nil {
		t.Fatal(err)
	}
	if _, err := ConvertWith("x", Plaintext, Options{TableMode: "grid"}); !errors.Is(err, ErrInvalidInput) {
		t.Fatalf("invalid table mode: %v", err)
	}
}

func TestStrictDraftTable(t *testing.T) {
	if _, err := ConvertWith("| A |\n|---|\n| 1 |", Plaintext, Options{TableMode: TableCards, Policy: Strict}); !errors.Is(err, ErrLoss) {
		t.Fatalf("got %v", err)
	}
}

func TestStripTracking(t *testing.T) {
	cases := map[string]string{
		"https://a.example/p?utm_source=x":                     "https://a.example/p",
		"https://a.example/p?b=%20&utm_term=x&a=1#utm_source=": "https://a.example/p?b=%20&a=1#utm_source=",
		"https://a.example/p?UTM_Source=x&id=1":                "https://a.example/p?id=1",
		"https://a.example/p?token=t&utm_source=x":             "https://a.example/p?token=t&utm_source=x",
		"https://a.example/p?X-Goog-Signature=s&utm_source=x":  "https://a.example/p?X-Goog-Signature=s&utm_source=x",
		"https://a.example/p?a=%zz&utm_source=x":               "https://a.example/p?a=%zz&utm_source=x",
		"https://a.example/p?a&&utm_source=x":                  "https://a.example/p?a&&utm_source=x",
		"mailto:a@example.org?utm_source=x":                    "mailto:a@example.org?utm_source=x",
		"https://a.example/p?ref=x":                            "https://a.example/p?ref=x",
	}
	badFragment := "https://a.example/p?utm_source=x&a=1#invalid%zz"
	cases[badFragment] = badFragment
	for in, want := range cases {
		if got := stripTracking(in); got != want {
			t.Errorf("stripTracking(%q) = %q, want %q", in, got, want)
		}
	}
}

func TestDraftMathBounds(t *testing.T) {
	input := strings.Repeat("$a", 20000)
	if _, err := ConvertWith(input, Plaintext, Options{AIDraft: true, MaxInputLength: 131072}); err != nil {
		t.Fatal(err)
	}
	// Two-byte scalars distinguish a byte budget from a rune or UTF-16 budget.
	// These are valid short variable expressions even at the boundary.
	body := strings.Repeat("α+", 341) + "x"
	if len(body) != maxMathBytes {
		t.Fatalf("test length = %d", len(body))
	}
	for _, delimiters := range [][2]string{{"$", "$"}, {"$$", "$$"}, {`\(`, `\)`}, {`\[`, `\]`}} {
		open, close := delimiters[0], delimiters[1]
		for _, suffix := range []string{"", "1"} {
			source := open + body + suffix + close
			want := body
			if suffix != "" {
				want = source
			}
			got, err := ConvertWith(source, Plaintext, aiDraft)
			if err != nil || got.Text != want {
				t.Errorf("wrong output for %q and %d-byte formula: %v", open, len(body+suffix), err)
			}
		}
	}
}

func FuzzAIDraft(f *testing.F) {
	for _, s := range []string{"$x^2$", `\(a\)`, "$$\na\n$$", "| a | b |\n|-|-|\n| 1 |", "> [!NOTE]\n> x", "1. a\n10. b", "https://a.example/?utm_source=x)"} {
		f.Add(s)
	}
	f.Fuzz(func(t *testing.T, s string) {
		for _, target := range []Target{Plaintext, Email, WhatsApp, GoogleChat, Telegram} {
			for _, opts := range []Options{{AIDraft: true}, {TableMode: TableCards}, {AIDraft: true, TableMode: TableCode}} {
				r, err := ConvertWith(s, target, opts)
				if err == nil && (!utf8.ValidString(r.Text) || r.HTML != nil && !utf8.ValidString(*r.HTML)) {
					t.Fatal("invalid output encoding")
				}
			}
		}
	})
}

func TestDraftKeepsCompleteLongSignedURL(t *testing.T) {
	u := "https://example.org/a?utm_source=assistant&part=" + strings.Repeat("a", 2400) + "&sig=exact_"
	r, err := ConvertWith(u, Email, aiDraft)
	if err != nil || r.Text != u || r.HTML == nil || !strings.Contains(*r.HTML, `href="`+strings.ReplaceAll(u, "&", "&amp;")+`"`) {
		t.Error("lost part of the signed destination", err)
	}
}
