import assert from "node:assert/strict";
import test from "node:test";
import { convert, toMessages } from "mdto-messages";

const draft = (input, target = "plaintext", extra = {}) =>
  convert(input, target, { aiDraft: true, ...extra });
const codes = (result) => result.diagnostics.map((d) => d.code);

test("options are validated and default output omits hasTable", () => {
  assert.equal("hasTable" in convert("| A |\n|---|\n| 1 |"), false);
  assert.throws(() => convert("x", "plaintext", { aiDraft: "yes" }), {
    code: "INVALID_INPUT",
  });
  assert.throws(() => convert("x", "plaintext", { tableMode: "grid" }), {
    code: "INVALID_INPUT",
  });
  assert.throws(() => convert("x", "plaintext", { unknown: 1 }), {
    code: "INVALID_INPUT",
  });
  assert.equal(draft("no table").hasTable, false);
  assert.equal(draft("| A |\n|---|\n| 1 |").hasTable, true);
  assert.equal(
    convert("| A |\n|---|\n| 1 |", "plaintext", { tableMode: "cards" })
      .hasTable,
    true,
  );
  assert.equal(draft("`| A |`").hasTable, false);
});

test("body APIs reject draft opt-ins and accept explicit defaults", () => {
  assert.throws(() => toMessages("x", "telegram", { aiDraft: true }), {
    code: "INVALID_INPUT",
  });
  assert.throws(() => toMessages("x", "whatsapp", { tableMode: "code" }), {
    code: "INVALID_INPUT",
  });
  assert.deepEqual(
    toMessages("x", "slack", { aiDraft: false, tableMode: "auto" }),
    toMessages("x", "slack"),
  );
});

test("simple math becomes Unicode and unknown math stays verbatim", () => {
  assert.equal(draft("Area $x^2$ and $a_1 + b_{10}$.").text, "Area x² and a₁ + b₁₀.");
  assert.equal(draft("Limit \\(n \\to \\infty\\)").text, "Limit n → ∞");
  assert.equal(draft("Total $$\\pi \\approx 3.14$$").text, "Total π ≈ 3.14");
  assert.equal(draft("\\[E = mc^2\\]").text, "E = mc²");
  assert.equal(draft(String.raw`\(e \approx 2{,}71828\)`).text, "e ≈ 2,71828");
  assert.equal(draft(String.raw`$\lfloor n/e \rfloor$`).text, "⌊n/e⌋");
  assert.equal(draft(String.raw`$x/\frac{1}{20}^2$`).text, "x/(1/20)²");
  assert.equal(draft(String.raw`$\xrightarrow{n \to \infty}$`).text, "—[n → ∞]→");
  for (const source of [
    "$\\frac{a+\\unknown}{c}$",
    "$\\xrightarrow{\\sqrt{}}$",
    "$2{,}x$",
    "\\(\\sqrt{2\\)",
    "$x^{}$",
    "\\[x^\\unknown\\]",
  ])
    assert.equal(draft("See " + source + " here").text, "See " + source + " here");
});

test("currency, products, code, URLs and escaped brackets are not math", () => {
  assert.equal(draft("Costs $5 and $10 today.").text, "Costs $5 and $10 today.");
  assert.equal(draft("Compute 2*3*4 now").text, "Compute 2*3*4 now");
  assert.equal(draft("Use `$x^2$` and {x^2}").text, "Use $x^2$ and {x^2}");
  assert.equal(
    draft("Go https://example.org/a$x^2$b now").text,
    "Go https://example.org/a$x^2$b now",
  );
  assert.equal(draft("A \\[note\\] stays").text, "A [note] stays");
  assert.equal(draft("```\n$x^2$\n```").text, "$x^2$");
  assert.equal(
    convert("Compute 2*3*4 now", "html", { aiDraft: true }).html,
    "<p>Compute 2*3*4 now</p>",
  );
});

test("default output is unchanged without aiDraft", () => {
  assert.equal(convert("Area $x^2$ 【1†src】").text, "Area $x^2$ 【1†src】");
  assert.equal(convert("```\na`b\n```", "whatsapp").text, "a`b");
});

test("chat code uses safe fences and falls back to literal lines", () => {
  assert.equal(draft("```\nconst a = `x`;\n```", "whatsapp").text, "```\nconst a = `x`;\n```");
  assert.equal(draft("Use `a``b` now", "google-chat").text, "Use ```a``b``` now");
  assert.equal(draft("Use `x` now", "telegram").text, "Use `x` now");
  const fenced = draft("````\nA\n```\nB\n````", "whatsapp");
  assert.equal(fenced.text, "    A\n    ```\n    B");
  assert.deepEqual(codes(fenced), ["FORMAT_AS_TEXT"]);
  const chat = draft("````\n```\n````", "google-chat");
  assert.equal(chat.text, "    ```");
  assert.deepEqual(codes(chat), ["FORMAT_AS_TEXT"]);
  const span = draft("Use ``` `` ``` here", "whatsapp");
  assert.equal(span.text, "Use `` here");
  assert.deepEqual(codes(span), ["FORMAT_AS_TEXT"]);
});

test("headings with an inner strong child avoid nested bold markers", () => {
  assert.equal(draft("## **Total** due", "whatsapp").text, "*Total* due");
  assert.equal(convert("## **Total** due", "whatsapp").text, "**Total* due*");
});

test("legacy citations become references and footnotes stay intact", () => {
  assert.equal(draft("Fact 【4†source】.").text, "Fact [4].");
  const notes = draft("Ref[^n].\n\n[^n]: Note.");
  assert.equal(notes.text, "Ref[1].\n\n[1] Note.");
  const email = draft("Ref[^n].\n\n[^n]: Note.", "email");
  assert.match(email.html, /<div><p>\[1\] Note\.<\/p><\/div>/);
});

test("tracking parameters are removed only from ordinary URLs", () => {
  assert.equal(
    draft("[Shop](https://example.org/p?id=7&utm_source=x&b=%20#top)", "html").html,
    '<p><a href="https://example.org/p?id=7&amp;b=%20#top">Shop</a></p>',
  );
  assert.equal(
    draft("Visit https://example.org/?utm_medium=mail.").text,
    "Visit https://example.org/.",
  );
  assert.equal(
    draft("<https://example.org/?utm_source=x&q=1>").text,
    "https://example.org/?q=1",
  );
  for (const url of [
    "https://bucket.example/o?X-Amz-Signature=ab&utm_source=x",
    "https://storage.example/o?X-Goog-Credential=c&utm_source=x",
    "https://example.org/a?sig=s&utm_source=x",
    "https://example.org/a?%zz=1&utm_source=x",
    "https://example.org/a?token=t&utm_source=x",
    "https://example.org/a?x=1;utm_source=x",
  ])
    assert.equal(draft("Go " + url + " now").text, "Go " + url + " now");
  assert.equal(
    draft("`https://example.org/?utm_source=x`").text,
    "https://example.org/?utm_source=x",
  );
  assert.equal(
    draft("(see https://example.org/a_(b))").text,
    "(see https://example.org/a_(b))",
  );
});

test("email drafts make safe bare URLs clickable", () => {
  assert.equal(
    draft("Docs: https://example.org/x?utm_campaign=c).", "email").html,
    '<p>Docs: <a href="https://example.org/x">https://example.org/x</a>).</p>',
  );
  assert.equal(
    draft("Bad https:///missing", "email").html,
    "<p>Bad https:///missing</p>",
  );
});

test("redundant parentheses around a link flatten in plain text", () => {
  assert.equal(
    draft("Read ([guide](https://example.org)).").text,
    "Read guide (https://example.org).",
  );
  assert.equal(
    draft("(see [guide](https://example.org) first)").text,
    "(see guide (https://example.org) first)",
  );
});

test("table text uses em dashes and header-only labeled rows", () => {
  assert.equal(draft("| A | B |\n|---|---|\n| 1 |  |").text, "A: 1\nB: —");
  assert.equal(draft("| A | B |\n|---|---|").text, "A: —\nB: —");
  assert.equal(convert("| A | B |\n|---|---|").text, "A | B");
  assert.equal(draft("| A | B\n1 | 2 |").text, "| A | B\n1 | 2 |");
});

test("card and code table modes work with and without aiDraft", () => {
  const source = "| Item | Qty |\n|:--|--:|\n| Tea | 2 |\n| Cake |  |";
  const cards = convert(source, "html", { tableMode: "cards" });
  assert.equal(
    cards.html,
    "<p>Item: Tea<br>Qty: 2</p><p>Item: Cake<br>Qty: —</p>",
  );
  assert.deepEqual(codes(cards), ["TABLE_AS_ROWS"]);
  const code = convert(source, "whatsapp", { tableMode: "code" });
  assert.equal(code.text, "```\nItem | Qty\nTea | 2\nCake | —\n```");
  assert.equal(
    convert(source, "email", { tableMode: "code" }).html,
    "<pre><code>Item | Qty\nTea | 2\nCake | —</code></pre>",
  );
  assert.equal(
    convert(source, "plaintext", { tableMode: "code" }).text,
    "Item | Qty\nTea | 2\nCake | —",
  );
});

test("email draft tables carry fixed inline styles from the delimiter row", () => {
  const html = draft("| L | R |\n|:--|--:|\n| a | b |", "email").html;
  assert.match(html, /^<table style="border-collapse:collapse">/);
  assert.match(html, /<th style="[^"]*text-align:left">L<\/th>/);
  assert.match(html, /<td style="[^"]*text-align:right">b<\/td>/);
  const injected = draft('| <b style="x">A</b> |\n|---|\n| 1 |', "email").html;
  assert.doesNotMatch(injected, /style="x"/);
});

test("ordered lists keep source numbers and quotes keep their depth", () => {
  assert.equal(draft("1. one\n10. ten").text, "1. one\n10. ten");
  assert.equal(draft("> outer\n>\n> > inner").text, "> outer\n> \n> > inner");
  assert.deepEqual(codes(draft("> quote", "threema")), ["FORMAT_AS_TEXT"]);
  assert.equal(draft("> quote", "threema").text, "> quote");
  assert.equal(draft("> [!NOTE]\n> Back up first.", "whatsapp").text, "> Note: Back up first.");
  assert.equal(
    draft("> [!WARNING]\n> Hot.", "html").html,
    "<blockquote><p>Warning: Hot.</p></blockquote>",
  );
});

test("rich callout labels separate the first formatted word", () => {
  for (const target of ["slack", "teams"]) {
    assert.equal(
      draft("> [!TIP]\n> **Next** step", target).html,
      "<blockquote><p>Tip: <strong>Next</strong> step</p></blockquote>",
    );
    assert.equal(draft("> [!TIP]", target).html, "<blockquote><p>Tip:</p></blockquote>");
  }
});

test("long signed bare URLs keep the complete query and destination", () => {
  const url = "https://example.org/a?utm_source=assistant&part=" + "a".repeat(2400) + "&sig=exact_";
  const result = draft(url, "email");
  assert.equal(result.text, url);
  assert.ok(result.html.includes('href="' + url.replaceAll("&", "&amp;") + '"'));
});

test("oversized paired formulas stay literal including Markdown punctuation", () => {
  const expression = "a".repeat(1500) + "\\frac{*x*}{b}";
  for (const [open, close] of [["$", "$"], ["$$", "$$"], ["\\(", "\\)"], ["\\[", "\\]"]]) {
    const source = open + expression + close;
    assert.equal(draft(source).text, source);
  }
});

test("nested calculus preserves both bounds and grouping", () => {
  assert.equal(draft("$$\\int_1^{\\infty} \\sqrt{1 + \\frac{1}{x^4}} \\, dx$$").text,
    "∫[1, ∞] √(1 + (1/x⁴)) dx");
});

test("math cannot synthesize tags or channel mentions", () => {
  for (const target of ["plaintext", "html", "slack"]) {
    for (const raw of ["$<\\text{img src=x onerror=alert(1)}>$", "$\\lt\\text{!channel}\\gt$"]) {
      const result = draft(raw, target);
      assert.equal(result.text, raw);
      if (result.html) assert.doesNotMatch(result.html, /<img|<!channel>/i);
    }
  }
});

test("math groups are bounded independently of the byte budget", () => {
  const root = n => "$" + "\\sqrt{".repeat(n) + "x" + "}".repeat(n) + "$";
  assert.equal(draft(root(16)).text, "√(".repeat(16) + "x" + ")".repeat(16));
  assert.equal(draft(root(17)).text, root(17));
  const oversized = "$\\text{" + "漢".repeat(340) + "}$";
  assert.equal(draft(oversized).text, oversized);
});
