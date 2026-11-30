import assert from "node:assert/strict";
import test from "node:test";
import { readFileSync } from "node:fs";
import { diagnostics, convert } from "../dist/index.js";

const fixtures = JSON.parse(
  readFileSync(new URL("../spec/conformance.json", import.meta.url)),
);
const outputs = ["html", "plaintext", "email"];
for (const fixture of fixtures) {
  for (const destination of outputs) {
    test(fixture.name + " / " + destination, () => {
      const plain = destination === "plaintext";
      const result = convert(fixture.input, destination);
      assert.deepEqual(result, {
        target: destination,
        text: fixture.text,
        format: plain ? "text" : "html",
        diagnostics: (plain
          ? (fixture.textWarnings ?? fixture.warnings)
          : fixture.warnings
        ).map((code) => ({ code, ...diagnostics[code] })),
        ...(plain ? {} : { html: fixture.html }),
      });
    });
  }
}
test("unknown targets, invalid Unicode and oversized input have typed errors", () => {
  const atLimit = "😀".repeat(16384);
  assert.equal(convert(atLimit, "plaintext").text, atLimit);
  for (const [input, dest, code] of [
    ["x", "missing", "UNKNOWN_TARGET"],
    [atLimit + "x", outputs[0], "LIMIT"],
    ["\ud800", outputs[0], "INVALID_INPUT"],
  ]) {
    assert.throws(() => convert(input, dest), { code });
  }
});
test("strict policy rejects loss and footnotes become numbered references", () => {
  assert.equal(
    convert("Reference[^x]\n\n[^x]: printable", outputs[0]).text,
    "Reference[1]\n\n[1] printable",
  );
  assert.throws(
    () => convert("[x](/relative)", outputs[0], { policy: "strict" }),
    {
      code: "LOSS",
    },
  );
});
test("raw tags become literal text and ambiguous URLs are omitted", () => {
  const result = convert("<aside>hello</aside>", outputs[0]);
  assert.match(result.html, /&lt;aside&gt;/);
  assert.deepEqual(
    result.diagnostics.map((d) => d.code),
    ["RAW_HTML_LITERAL"],
  );
  assert.deepEqual(
    convert("[item](file:///notes)", outputs[0]).diagnostics.map((d) => d.code),
    ["LINK_OMITTED"],
  );
});
test("deterministic output over a fixed Unicode corpus", () => {
  const parts = ["*", "👩🏽‍💻", "<", ">", "a", "\n", "[", "]", "|", "é", "\u200b"];
  let seed = 123456;
  for (let i = 0; i < 300; i++) {
    let input = "";
    for (let j = 0; j < 40; j++) {
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
      input += parts[seed % parts.length];
    }
    assert.deepEqual(convert(input, outputs[0]), convert(input, outputs[0]));
  }
});
for (const target of ["whatsapp", "threema", "signal"]) {
  test(
    target + " paste preserves the message and uses documented emphasis",
    () => {
      const result = convert("# News\n\n**Ready**, *next*, ~~old~~.", target);
      assert.equal(
        result.text,
        target === "signal"
          ? "News\n\nReady, next, old."
          : "*News*\n\n*Ready*, _next_, ~old~.",
      );
      assert.equal(result.html, undefined);
    },
  );
}

test("numeric references follow the Markdown scalar rules in one pass", () => {
  const source = "&#128; &#xFDD0; &#x1FFFF; &#0000065; &#00000065; &amp;#128;";
  assert.equal(convert(source, "plaintext").text, "� � � A &#00000065; &#128;");
});

test("an angle autolink keeps literal references in its URL and display label", () => {
  const url = "https://example.org/?q=&amp;";
  const result = convert("<" + url + ">", "html");
  assert.equal(result.text, url);
  assert.equal(
    result.html,
    '<p><a href="https://example.org/?q=&amp;amp;">https://example.org/?q=&amp;amp;</a></p>',
  );
});

test("explicit and reference link destinations preserve escaped ampersands", () => {
  for (const source of [
    String.raw`[label](https://example.org/?q=\&amp; "title")`,
    "[label][ref]\n\n" + String.raw`[ref]: <https://example.org/?q=\&amp;>`,
  ]) {
    assert.equal(
      convert(source, "plaintext").text,
      "label (https://example.org/?q=&amp;)",
    );
  }
});

test("literal HTML blocks preserve trailing horizontal whitespace", () => {
  const source = "<div>example</div>  \n\nNext";
  assert.equal(convert(source, "plaintext").text, source);
});

test("conversion limits count UTF-16 units and permit explicitly larger inputs", () => {
  assert.equal(convert("😀", "plaintext", { maxInputLength: 2 }).text, "😀");
  assert.throws(() => convert("😀", "plaintext", { maxInputLength: 1 }), {
    code: "LIMIT",
  });
  const long = "a".repeat(64000);
  assert.throws(() => convert(long), { code: "LIMIT" });
  assert.equal(
    convert(long, "plaintext", { maxInputLength: 64000 }).text,
    long,
  );
  for (const maxInputLength of [0, -1, 1.5, 131073, "99", null]) {
    assert.throws(() => convert("x", "html", { maxInputLength }), {
      code: "INVALID_INPUT",
    });
  }
});
test("international domains keep authored path, scheme and port", () => {
  const href = "HTTPS://bücher.example:443/a%2Fb?q=x#top";
  assert.equal(
    convert("[B](" + href + ")").text,
    "B (HTTPS://bücher.example:443/a%2Fb?q=x#top)",
  );
});

test("display Unicode only for validated Latin hosts and preserve destination URLs", () => {
  assert.equal(convert("<https://müller.de>").text, "https://müller.de");
  assert.equal(convert("<https://aа.de>").text, "https://xn--a-8sb.de");
  assert.equal(
    convert("[x](https://xn--mller-kva.de)").text,
    "x (https://xn--mller-kva.de)",
  );
  assert.equal(
    convert("[Müller](https://müller.de)", "email").html,
    '<p><a href="https://xn--mller-kva.de">Müller</a></p>',
  );
});

test("WhatsApp preserves digit-delimited numeric products without changing other emphasis", () => {
  assert.equal(
    convert("2*3*4 and 10*20*30", "whatsapp").text,
    "2*3*4 and 10*20*30",
  );
  assert.equal(
    convert("2*three*4 and *3* and `2*3*4`", "whatsapp").text,
    "2_three_4 and _3_ and `2*3*4`",
  );
  assert.equal(convert("2*3*4", "google-chat").text, "2_3_4");
});

test("invalid target and options errors explain the accepted values", () => {
  assert.throws(() => convert("x", "WhatsApp"), {
    code: "UNKNOWN_TARGET",
    message: /WhatsApp.*whatsapp/,
  });
  assert.throws(() => convert("x", "whatsapp", { strict: true }), {
    code: "INVALID_INPUT",
    message: /policy/,
  });
});

test("international hostnames use portable DNS labels and keep numeric names", () => {
  for (const host of [
    "🔗.example",
    "-bücher.example",
    "a".repeat(62) + "ü.example",
    "a\u200Db.example",
  ]) {
    const result = convert("[label](https://" + host + "/)");
    assert.deepEqual(
      result.diagnostics.map((d) => d.code),
      ["LINK_OMITTED"],
    );
  }
  assert.equal(convert("[label](https://１/)").text, "label (https://1/)");
});
