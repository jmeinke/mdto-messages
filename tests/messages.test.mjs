import assert from "node:assert/strict";
import test from "node:test";
import { readFileSync } from "node:fs";
import { convert, diagnostics, toMessages } from "mdto-messages";
import { chunks } from "../dist/flatten.js";
import { parseDocument } from "../dist/render.js";
const fixtures = JSON.parse(
  readFileSync(new URL("../spec/messages.json", import.meta.url)),
);
for (const f of fixtures)
  test(f.name, () => {
    assert.deepEqual(toMessages(f.input, f.target), {
      messages: f.messages,
      diagnostics: f.warnings.map((code) => ({ code, ...diagnostics[code] })),
    });
    if (f.target === "slack") {
      const strict = () => toMessages(f.input, f.target, { policy: "strict" });
      if (f.warnings.length) assert.throws(strict, { code: "LOSS" });
      else assert.deepEqual(strict().messages, f.messages);
    }
  });
test("chunks rejects invalid UTF-16 limits", () => {
  for (const limit of [1.5, 0, -1, NaN, Infinity])
    assert.throws(() => chunks("abc", limit), RangeError);
});

test("chunks stops when the next character cannot fit", () => {
  assert.throws(() => chunks("a😀", 1), { code: "LIMIT" });
  assert.deepEqual(chunks("ab", 1), [
    { start: 0, text: "a" }, { start: 1, text: "b" },
  ]);
  assert.deepEqual(chunks("a😀", 2), [
    { start: 0, text: "a" }, { start: 1, text: "😀" },
  ]);
});

test("split Telegram bold at a scalar boundary and rebase offsets", () => {
  const s = "😀".repeat(3000);
  const r = toMessages("**" + s + "**", "telegram");
  assert.equal(r.messages.length, 2);
  assert.equal(r.messages.map((m) => m.text).join(""), s);
  for (const msg of r.messages)
    assert.deepEqual(msg.entities, [
      { type: "bold", offset: 0, length: msg.text.length },
    ]);
});
test("document nodes carry semantic links and literal Unicode", () => {
  const p = parseDocument("[a &amp; b](https://example.org)").root.children[0];
  assert.equal(p.children[0].url, "https://example.org");
  assert.equal(p.children[0].children[0].text, "a & b");
});
const profiles = JSON.parse(
  readFileSync(new URL("../spec/profiles.json", import.meta.url)),
);
for (const f of profiles)
  test(f.name, () => {
    const run = () => convert(f.input, f.target, { policy: f.policy, ...f.options });
    if (f.error) {
      assert.throws(run, { code: f.error });
      return;
    }
    const r = run();
    assert.equal(Boolean(r.hasTable), Boolean(f.hasTable));
    assert.equal(r.text, f.text);
    assert.equal(r.html ?? null, f.html);
    assert.deepEqual(
      r.diagnostics.map((d) => d.code),
      f.warnings,
    );
  });
test("mobile table bodies count supplementary characters and layout at the limit", () => {
  const start = "| A | B |\n|---|---|\n| " + "😀".repeat(2042);
  assert.equal(toMessages(start + " | |", "whatsapp").messages.length, 1);
  assert.throws(() => toMessages(start + "x | |", "whatsapp"), { code: "LIMIT" });
});
test("single-body adapters enforce byte and Unicode-unit limits", () => {
  assert.throws(() => toMessages("😀".repeat(876), "threema"), {
    code: "LIMIT",
  });
  assert.throws(() => toMessages("a".repeat(4097), "whatsapp"), {
    code: "LIMIT",
  });
  assert.throws(() => toMessages("x".repeat(7001), "viber"), {
    code: "LIMIT",
  });
  assert.throws(() => toMessages("a".repeat(32100), "google-chat"), {
    code: "LIMIT",
  });
  assert.throws(() => toMessages("a".repeat(24100), "teams"), {
    code: "LIMIT",
  });
});
test("capability outputs and diagnostic metadata are input-free", () => {
  const value = convert("[private label](/relative)", "email");
  assert.equal(value.format, "html");
  assert.equal(value.diagnostics[0].code, "LINK_OMITTED");
  assert.doesNotMatch(
    JSON.stringify(value.diagnostics),
    /private label|relative\)/,
  );
});

test("footnotes keep their paragraph boundaries in API messages", () => {
  const md = "Ref[^n].\n\n[^n]: First.\n\n    Second.";
  assert.equal(
    toMessages(md, "telegram").messages[0].text,
    "Ref[1].\n\n[1] First.\n\nSecond.",
  );
});
test("flattened quote and nested list report a single style loss", () => {
  for (const target of ["telegram", "discord"]) {
    for (const source of ["> Quote", "> - one\n>   - two"]) {
      assert.deepEqual(
        toMessages(source, target).diagnostics.map((d) => d.code),
        ["FORMAT_AS_TEXT"],
      );
      assert.throws(() => toMessages(source, target, { policy: "strict" }), {
        code: "LOSS",
      });
    }
  }
});
test("Discord escapes angle markers and punctuation in invalid URL candidates", () => {
  const input =
    "Use `<tag>` and https:///missing_host or https://example.org/a_b";
  assert.equal(
    toMessages(input, "discord").messages[0].content,
    String.raw`Use \<tag\> and https:///missing\_host or https://example.org/a_b`,
  );
});
test("semantic text normalizes CR and CRLF from character references", () => {
  const [node] = parseDocument("left&#13;&#10;middle&#13;right").root
    .children[0].children;
  assert.equal(node.text, "left\nmiddle\nright");
});
test("direct conversion ignores one leading Unicode BOM", () => {
  const destination = "whatsapp";
  for (const prefix of ["\uFEFF", "\uFEFF\uFEFF"]) {
    const input = prefix + "**hello**";
    const result = convert(input, destination);
    assert.equal(result.text, prefix.slice(1) + "*hello*");
  }
});
test("Telegram enforces its entity budget at the boundary", () => {
  const words = Array(101).fill("**OK**");
  assert.equal(
    toMessages(words.slice(1).join(" "), "telegram").messages[0].entities
      .length,
    100,
  );
  assert.throws(() => toMessages(words.join(" "), "telegram"), {
    code: "LIMIT",
  });
});
test("generated drafts preserve their rendered text and stay within API budgets", () => {
  const parts = [
    "ready",
    "😀",
    "*next*",
    "**bold**",
    "`value`",
    "[link](https://example.org)",
    "a &amp; b",
  ];
  let seed = 4711;
  const pick = () =>
    parts[
      (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) % parts.length
    ];
  const content = (node) => node.text ?? node.children.map(content).join("");
  for (let i = 0; i < 36; i++) {
    const input = Array.from({ length: 8 + i }, pick).join(" ");
    const tree = parseDocument(input);
    const visible = content(tree.root);
    const telegram = toMessages(input, "telegram").messages;
    assert.equal(telegram.map((m) => m.text).join(""), visible);
    for (const { text, entities } of telegram) {
      assert.ok(text.length <= 4096);
      for (const e of entities)
        assert.ok(
          e.offset >= 0 && e.length > 0 && e.offset + e.length <= text.length,
        );
    }
    const slack = toMessages(input, "slack").messages;
    const slackText = slack
      .flatMap((m) => m.blocks[0].elements[0].elements)
      .map((e) => e.text)
      .join("");
    assert.equal(slackText, visible);
    for (const m of toMessages(input, "discord").messages) {
      assert.ok(m.content.length <= 2000);
      assert.deepEqual(m.allowed_mentions.parse, []);
    }
    for (const target of [
      "whatsapp",
      "google-chat",
      "teams",
      "viber",
      "threema",
    ]) {
      const { messages } = toMessages(input, target);
      assert.equal(messages.length, 1);
      assert.deepEqual(messages, JSON.parse(JSON.stringify(messages)));
    }
  }
});

test("Discord preserves markup-like URL paths in angle autolinks", () => {
  for (const path of ["a__b", "a~b", "a|b", "a[b]", "a*b", "a`b"]) {
    const url = "https://example.org/" + path;
    assert.equal(
      toMessages("[page](" + url + ")", "discord").messages[0].content,
      "page \\(<" + url + ">\\)",
    );
  }
});

test("footnote list blocks keep their boundary after a paragraph", () => {
  const input = "Ref[^n].\n\n[^n]: First.\n\n    - one\n    - two";
  assert.equal(
    toMessages(input, "telegram").messages[0].text,
    "Ref[1].\n\n[1] First.\n\n- one\n- two",
  );
});
test("adjacent literal HTML blocks stay separate in HTML and API output", () => {
  const input = "<div>A</div>\n\n<div>B</div>";
  const result = convert(input, "html");
  assert.equal(
    result.html,
    "<p>&lt;div&gt;A&lt;/div&gt;</p><p>&lt;div&gt;B&lt;/div&gt;</p>",
  );
  assert.equal(toMessages(input, "telegram").messages[0].text, input);
  assert.equal(
    toMessages(input, "slack")
      .messages[0].blocks[0].elements.map((block) =>
        block.elements.map((e) => e.text).join(""),
      )
      .join("\n\n"),
    input,
  );
});
test("Telegram retains a linked code label's destination", () => {
  const input = "[`docs`](https://example.org)";
  const result = toMessages(input, "telegram");
  assert.deepEqual(result, {
    messages: [
      {
        text: "docs",
        entities: [
          {
            type: "text_link",
            offset: 0,
            length: 4,
            url: "https://example.org",
          },
        ],
      },
    ],
    diagnostics: [
      { code: "ENTITY_SIMPLIFIED", ...diagnostics.ENTITY_SIMPLIFIED },
    ],
  });
  assert.throws(() => toMessages(input, "telegram", { policy: "strict" }), {
    code: "LOSS",
  });
});
test("Unicode next-line and zero-width no-break spaces delimit Discord URLs and blank batches", () => {
  for (const whitespace of ["\u0085", "\uFEFF"]) {
    const input = "https://example.org/a_b" + whitespace + "next.part";
    assert.equal(
      toMessages(input, "discord").messages[0].content,
      "https://example.org/a_b" + whitespace + "next\\.part",
    );
    for (const target of [
      "slack",
      "telegram",
      "discord",
      "whatsapp",
      "google-chat",
      "teams",
      "threema",
      "viber",
    ]) {
      assert.deepEqual(toMessages(" " + whitespace + " ", target), {
        messages: [],
        diagnostics: [{ code: "EMPTY_MESSAGE", ...diagnostics.EMPTY_MESSAGE }],
      });
    }
  }
});

test("Slack keeps ordered list numbering around nested lists and native quote and pre blocks", () => {
  const source = "3. a\n   - nested\n4. b\n\n> **quote**\n\n```\ncode\n```";
  const text = (value) => ({ type: "text", text: value });
  const section = (value) => ({
    type: "rich_text_section",
    elements: [text(value)],
  });
  assert.deepEqual(
    toMessages(source, "slack", { policy: "strict" }).messages[0].blocks[0]
      .elements,
    [
      {
        type: "rich_text_list",
        style: "ordered",
        offset: 2,
        elements: [section("a")],
      },
      {
        type: "rich_text_list",
        style: "bullet",
        indent: 1,
        elements: [section("nested")],
      },
      {
        type: "rich_text_list",
        style: "ordered",
        offset: 3,
        elements: [section("b")],
      },
      {
        type: "rich_text_quote",
        elements: [{ ...text("quote"), style: { bold: true } }],
      },
      { type: "rich_text_preformatted", elements: [text("code")] },
    ],
  );
});

test("Slack splits native quotes and code without dropping styles or Unicode", () => {
  for (const [input, kind, src] of [
    ["> **" + "😀".repeat(1600) + "**", "rich_text_quote", "😀".repeat(1600)],
    [
      "```\n" + "x".repeat(3100) + "\n```",
      "rich_text_preformatted",
      "x".repeat(3100),
    ],
  ]) {
    const batch = toMessages(input, "slack", { policy: "strict" });
    assert.equal(batch.messages.length, 2);
    const parts = batch.messages.flatMap((body) => body.blocks[0].elements);
    assert.ok(parts.every((block) => block.type === kind));
    assert.equal(parts.map((b) => b.elements[0].text).join(""), src);
    if (kind === "rich_text_quote")
      assert.ok(parts.every((block) => block.elements[0].style.bold));
  }
});

test("Slack splits long ordered lists on item boundaries", () => {
  const md = "8. " + "a".repeat(1800) + "\n9. " + "b".repeat(1800);
  const batch = toMessages(md, "slack", { policy: "strict" });
  assert.deepEqual(
    batch.messages.map((m) => m.blocks[0].elements[0].offset),
    [7, 8],
  );
  assert.ok(
    batch.messages.every(
      (m) => m.blocks[0].elements[0].type === "rich_text_list",
    ),
  );
});

test("Discord budgets IDNA expansion before splitting draft text", () => {
  const url = "https://" + Array(21).fill("é").join(".");
  const markdown = Array(15)
    .fill("[x](" + url + ")")
    .join(" ");
  const batch = toMessages(markdown, "discord");
  assert.ok(batch.messages.length > 1);
  assert.ok(batch.messages.every((body) => body.content.length <= 2000));
});

test("Discord keeps invalid Unicode URL prefixes within the escaped body budget", () => {
  const host = Array(23).fill("é").join(".");
  const source =
    ".".repeat(900) + " https://" + host + "/" + "x".repeat(150) + "%zz";
  const { messages } = toMessages(source, "discord");
  assert.equal(messages.length, 2);
  assert.ok(messages.every(({ content }) => content.length <= 2000));
});

test("Slack bounds escaped fallbacks without clipping an entity or surrogate", () => {
  const prefix = "&".repeat(779) + "abcd";
  for (const last of ["<", "😀"]) {
    const raw = prefix + last;
    const { messages } = toMessages("`" + raw + "`", "slack");
    const [body] = messages;
    assert.equal(body.text, "&amp;".repeat(779) + "abcd…");
    assert.equal(body.blocks[0].elements[0].elements[0].text, raw);
  }
  const exact = toMessages("`" + "&".repeat(780) + "`", "slack");
  assert.equal(exact.messages[0].text, "&amp;".repeat(780));
});

test("Slack packs a long styled run between short blocks at scalar boundaries", () => {
  const text = "a".repeat(2993) + "😀" + "b".repeat(100);
  const batch = toMessages("lead\n\n**" + text + "**\n\ntail", "slack");
  const [first, second] = batch.messages;
  assert.equal(batch.messages.length, 2);
  const head = first.blocks[0].elements[1].elements[0];
  const rest = second.blocks[0].elements[0].elements[0];
  assert.equal(head.text, "a".repeat(2993));
  assert.equal(rest.text, "😀" + "b".repeat(100));
  assert.deepEqual(head.style, { bold: true });
  assert.deepEqual(rest.style, { bold: true });
  assert.equal(second.text, rest.text + "\n\ntail (2/2)");
});

test("Slack packs long native lists between adjacent paragraphs and preserves numbering", () => {
  const item = "x".repeat(1100);
  const source = "Intro\n\n8. " + item + "\n9. " + item + "\n10. " + item + "\n\nEnd.";
  const [first, second] = toMessages(source, "slack", { policy: "strict" }).messages;
  assert.equal(first.blocks[0].elements[1].offset, 7);
  assert.equal(first.blocks[0].elements[1].elements.length, 2);
  assert.equal(second.blocks[0].elements[0].offset, 9);
  assert.equal(second.text, "10. " + item + "\n\nEnd. (2/2)");
});

test("Slack moves an intact small item and a scalar that cannot fit to a new body", () => {
  const prefix = "x".repeat(2997);
  const long = "😀".repeat(1600);
  const batch = toMessages(prefix + "\n\n" + long, "slack");
  assert.equal(batch.messages[0].text, prefix + " (1/3)");
  assert.equal(batch.messages[1].text, "😀".repeat(1500) + " (2/3)");
  assert.equal(batch.messages[2].text, "😀".repeat(100) + " (3/3)");
  const pair = toMessages(prefix + "\n\ntwo", "slack");
  assert.deepEqual(pair.messages.map(body => body.text), [prefix + " (1/2)", "two (2/2)"]);
});

test("the npm entry points expose conversion and keep document parsing internal", async () => {
  const api = await import("mdto-messages");
  assert.equal(typeof api.convert, "function");
  assert.equal(typeof api.toMessages, "function");
  assert.equal("parseDocument" in api, false);
  assert.equal("DraftBuffer" in api, false);
  await assert.rejects(import("mdto-messages/buffer"), {
    code: "ERR_PACKAGE_PATH_NOT_EXPORTED",
  });
});
