import json
import unittest
from pathlib import Path

from mdto_messages import ConversionError, convert


class Conformance(unittest.TestCase):
    def test_shared(self):
        fixtures = json.loads(
            (Path(__file__).resolve().parents[3] / "spec/conformance.json").read_text(
                encoding="utf-8"
            )
        )
        for f in fixtures:
            for target in ("plaintext", "html", "email"):
                with self.subTest(f=f["name"], target=target):
                    r = convert(f["input"], target)
                    self.assertEqual(r.text, f["text"])
                    self.assertEqual(
                        r.html, None if target == "plaintext" else f["html"]
                    )
                    self.assertEqual(
                        [d["code"] for d in r.diagnostics],
                        f.get("textWarnings", f["warnings"])
                        if target == "plaintext"
                        else f["warnings"],
                    )

    def test_task_checkbox_requires_literal_marker(self):
        for draft in (r"- \[x] prose", "- &#91;x] prose"):
            with self.subTest(draft=draft):
                self.assertEqual(convert(draft).text, "- [x] prose")
        self.assertEqual(convert("- [x] **ready**").text, "- ☑ ready")

    def test_limits(self):
        at_limit = "😀" * 16384
        self.assertEqual(convert(at_limit).text, at_limit)
        with self.assertRaises(ConversionError) as error:
            convert(at_limit + "x")
        self.assertEqual(error.exception.code, "LIMIT")
        for value, code in [("😀" * 16385, "LIMIT"), ("\ud800", "INVALID_INPUT")]:
            with self.assertRaisesRegex(ConversionError, code):
                convert(value)

    def test_messages(self):
        from mdto_messages import to_messages

        fixtures = json.loads(
            (Path(__file__).resolve().parents[3] / "spec/messages.json").read_text(
                encoding="utf-8"
            )
        )
        for f in fixtures:
            with self.subTest(name=f["name"]):
                actual = to_messages(f["input"], f["target"])
                self.assertEqual(actual.messages, f["messages"])
                self.assertEqual([d["code"] for d in actual.diagnostics], f["warnings"])

    def test_profiles(self):
        fixtures = json.loads(
            (Path(__file__).resolve().parents[3] / "spec/profiles.json").read_text(
                encoding="utf-8"
            )
        )
        for f in fixtures:
            with self.subTest(name=f["name"]):

                def run(f=f):
                    return convert(
                        f["input"],
                        f["target"],
                        policy=f.get("policy", "readable"),
                        ai_draft=f.get("options", {}).get("aiDraft", False),
                        table_mode=f.get("options", {}).get("tableMode", "auto"),
                    )

                if f.get("error"):
                    with self.assertRaisesRegex(ConversionError, f["error"]):
                        run()
                else:
                    r = run()
                    self.assertEqual(bool(r.has_table), f.get("hasTable", False))
                    self.assertEqual(
                        (r.text, r.html, [d["code"] for d in r.diagnostics]),
                        (f["text"], f["html"], f["warnings"]),
                    )

    def test_public_api_exposes_only_conversion_and_message_operations(self):
        from importlib.util import find_spec

        import mdto_messages

        self.assertIsNone(find_spec("mdto_messages.buffer"))
        self.assertIsNone(find_spec("mdto_messages.document"))
        for name in ("parse_document", "Document", "Node"):
            self.assertFalse(hasattr(mdto_messages, name))

    def test_telegram_split(self):
        from mdto_messages import to_messages

        text = "😀" * 3000
        result = to_messages("**" + text + "**", "telegram")
        self.assertEqual("".join(item["text"] for item in result.messages), text)
        for item in result.messages:
            self.assertEqual(
                item["entities"],
                [
                    {
                        "type": "bold",
                        "offset": 0,
                        "length": len(item["text"].encode("utf-16-le")) // 2,
                    }
                ],
            )

    def test_mixed_unicode_properties(self):
        import random

        from mdto_messages import to_messages
        from mdto_messages.core import _parse_document

        rng = random.Random(117)
        atoms = [
            "**bold**",
            "*i*",
            "~~old~~",
            "🖊️",
            "é",
            "`x`",
            "[x](https://example.org)",
            "a &amp; b",
        ]
        for _ in range(80):
            draft = " ".join(rng.choices(atoms, k=8))
            document = _parse_document(draft)

            def text(node):
                return node.text or "".join(text(child) for child in node.children)

            expected = text(document.root)
            body = to_messages(draft, "telegram").messages[0]
            self.assertEqual(body["text"], expected)
            data = expected.encode("utf-16-le")
            for entity in body["entities"]:
                start = entity["offset"] * 2
                end = start + entity["length"] * 2
                self.assertTrue(0 <= start < end <= len(data))
                self.assertTrue(data[start:end].decode("utf-16-le"))
            slack = to_messages(draft, "slack").messages[0]
            elements = slack["blocks"][0]["elements"][0]["elements"]
            self.assertEqual("".join(e["text"] for e in elements), expected)

    def test_document_normalization(self):
        from mdto_messages.core import _parse_document

        self.assertEqual(
            _parse_document("a&#13;b").root.children[0].children[0].text, "a\nb"
        )
        self.assertEqual(convert("\ufeff# Title", "html").html, "<h1>Title</h1>")
        self.assertEqual(
            [
                d["code"]
                for d in convert("[label](https://example.org/a\ufeffb)").diagnostics
            ],
            ["LINK_OMITTED"],
        )

    def test_strict_structure_and_entity_limit(self):
        from mdto_messages import to_messages

        for target in ("telegram", "discord"):
            for md in ("> quote", "- first\n  - second"):
                with self.assertRaisesRegex(ConversionError, "^LOSS:"):
                    to_messages(md, target, policy="strict")
        long = " ".join(["**b**"] * 100)
        self.assertEqual(
            len(to_messages(long, "telegram").messages[0]["entities"]), 100
        )
        with self.assertRaisesRegex(ConversionError, "^LIMIT:"):
            to_messages(long + " **b**", "telegram")

    def test_slack_notification_text_tracks_the_blocks_in_each_message(self):
        from mdto_messages import to_messages

        first = "A" * 3000
        messages = to_messages(first + "\n\n3. **Three**\n4. Four", "slack").messages
        self.assertEqual(
            [body["text"] for body in messages],
            [
                first + " (1/2)",
                "3. Three\n4. Four (2/2)",
            ],
        )
        self.assertTrue(all(body["mrkdwn"] is False for body in messages))

    def test_slack_fallback_escapes_controls_and_preserves_complete_entities(self):
        from mdto_messages import to_messages

        def code_message(text):
            return to_messages(f"`{text}`", "slack").messages[0]

        for literal, expected in [
            ("<&>", "&lt;&amp;&gt;"),
            ("&" * 780, "&amp;" * 780),
            ("&" * 779 + "abc😀z", "&amp;" * 779 + "abc😀…"),
            ("&" * 779 + "abcd😀", "&amp;" * 779 + "abcd…"),
            ("&" * 779 + "ab<&", "&amp;" * 779 + "ab…"),
        ]:
            with self.subTest(literal=literal[:10], length=len(literal)):
                message = code_message(literal)
                self.assertEqual(message["text"], expected)
                section = message["blocks"][0]["elements"][0]
                self.assertEqual(section["elements"][0]["text"], literal)

    def test_slack_packs_large_sections_with_their_neighbors(self):
        from mdto_messages import to_messages

        label = "😀" * 1501
        messages = to_messages(
            f"hi!\n\n> [{label}](https://example.org)\n\nbye", "slack"
        ).messages
        self.assertEqual(
            [m["text"] for m in messages],
            [
                "hi!\n\n" + "😀" * 1497 + " (1/2)",
                "😀" * 4 + "\n\nbye (2/2)",
            ],
        )
        sections = [m["blocks"][0]["elements"] for m in messages]
        for block in [sections[0][-1], sections[1][0]]:
            self.assertEqual(block["type"], "rich_text_quote")
            self.assertEqual(block["elements"][0]["url"], "https://example.org")

    def test_slack_packs_whole_list_items_beside_other_blocks(self):
        from mdto_messages import to_messages

        draft = "p" * 1500 + "\n\n9. " + "a" * 1400 + "\n10. " + "b" * 1700 + "\n\nEnd."
        messages = to_messages(draft, "slack", policy="strict").messages
        self.assertEqual(len(messages), 2)
        groups = [m["blocks"][0]["elements"] for m in messages]
        self.assertEqual(groups[0][1]["offset"], 8)
        self.assertEqual(groups[1][0]["offset"], 9)
        self.assertTrue(messages[1]["text"].endswith("\n\nEnd. (2/2)"))

    def test_slack_keeps_small_blocks_and_supplementary_scalars_whole(self):
        from mdto_messages import to_messages

        prefix = "a" * 2997
        for next_block in ("ok", "😀" * 1501):
            suffixes = ["ok"] if next_block == "ok" else ["😀" * 1500, "😀"]
            bodies = to_messages(prefix + "\n\n" + next_block, "slack").messages
            expected = [prefix, *suffixes]
            self.assertEqual(
                [b["text"] for b in bodies],
                [f"{text} ({i}/{len(expected)})" for i, text in enumerate(expected, 1)],
            )

    def test_slack_oversized_list_item_fills_previous_and_next_parts(self):
        from mdto_messages import to_messages

        draft = "Start\n\n- " + "x" * 3100 + "\n- done\n\nEnd"
        messages = to_messages(draft, "slack").messages
        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0]["text"], "Start\n\n- " + "x" * 2991 + " (1/2)")
        self.assertEqual(messages[1]["text"], "x" * 109 + "\n\n- done\n\nEnd (2/2)")

    def test_slack_native_blocks(self):
        from mdto_messages import to_messages

        draft = "4. **One**\n   - nested\n5. Two\n\n> quote\n\n```\ncode\n```"
        result = to_messages(draft, "slack", policy="strict")
        self.assertEqual(result.diagnostics, ())
        blocks = result.messages[0]["blocks"][0]["elements"]
        self.assertEqual(
            [e["type"] for e in blocks],
            ["rich_text_list"] * 3 + ["rich_text_quote", "rich_text_preformatted"],
        )
        self.assertEqual([e.get("offset") for e in blocks[:3]], [3, None, 4])
        self.assertEqual(blocks[1]["indent"], 1)
        self.assertTrue(blocks[0]["elements"][0]["elements"][0]["style"]["bold"])
        self.assertEqual(blocks[-1]["elements"], [{"type": "text", "text": "code"}])
        long_quote = to_messages("> " + "x" * 3001, "slack", policy="strict")
        self.assertEqual(
            [b["blocks"][0]["elements"][0]["type"] for b in long_quote.messages],
            ["rich_text_quote"] * 2,
        )
        mixed = to_messages("- a\n- b\n\n| a | b |\n|---|---|\n| 1 | 2 |", "slack")
        self.assertEqual(
            [b["type"] for b in mixed.messages[0]["blocks"][0]["elements"]],
            ["rich_text_list", "rich_text_section"],
        )
        self.assertEqual([d["code"] for d in mixed.diagnostics], ["TABLE_AS_ROWS"])

    def test_slack_splits_native_lists_and_keeps_links_across_scalar_boundaries(self):
        from mdto_messages import to_messages

        draft = "9. " + "a" * 1700 + "\n10. " + "b" * 1700 + "\n11. last"
        result = to_messages(draft, "slack", policy="strict")
        lists = [body["blocks"][0]["elements"][0] for body in result.messages]
        self.assertEqual([block["offset"] for block in lists], [8, 9])
        self.assertEqual([len(block["elements"]) for block in lists], [1, 2])
        label = "😀" * 1501
        quote = to_messages(
            f"> [{label}](https://example.org)", "slack", policy="strict"
        )
        quote_blocks = [body["blocks"][0]["elements"][0] for body in quote.messages]
        self.assertEqual(
            [block["type"] for block in quote_blocks], ["rich_text_quote"] * 2
        )
        links = [block["elements"][0] for block in quote_blocks]
        self.assertEqual([l["url"] for l in links], ["https://example.org"] * 2)
        self.assertEqual("".join(l["text"] for l in links), label)

    def test_discord_bounds_idn_expansion_before_splitting(self):
        from mdto_messages import to_messages

        url = "https://" + ".".join("é" for _ in range(21))
        markdown = " ".join([f"[x]({url})"] * 15)
        messages = to_messages(markdown, "discord").messages
        self.assertGreater(len(messages), 1)
        self.assertTrue(
            all(len(m["content"].encode("utf-16-le")) <= 4000 for m in messages)
        )

    def test_adjacent_raw_blocks_and_telegram_link_priority(self):
        from mdto_messages import to_messages

        raw = "<div>a</div>\n\n<div>b</div>"
        self.assertEqual(to_messages(raw, "telegram").messages[0]["text"], raw)
        result = to_messages("[`label`](https://example.org)", "telegram")
        self.assertEqual([d["code"] for d in result.diagnostics], ["ENTITY_SIMPLIFIED"])
        self.assertEqual(
            result.messages[0]["entities"],
            [
                {
                    "type": "text_link",
                    "offset": 0,
                    "length": 5,
                    "url": "https://example.org",
                }
            ],
        )

    def test_shared_message_whitespace(self):
        from mdto_messages import to_messages

        for sep in ("\x85", "\ufeff"):
            result = to_messages(" " + sep + " ", "telegram")
            self.assertEqual(result.messages, [])
            msg = to_messages("https://example.org/x" + sep + "a_b", "discord")
            self.assertEqual(
                msg.messages[0]["content"], "https://example.org/x" + sep + r"a\_b"
            )

    def test_footnote_backlinks_add_no_separator(self):
        draft = "ref[^x] and again[^x].\n\n[^x]: first\n\n    - item"
        for policy, sep in (("compact", "\n"), ("readable", "\n\n")):
            result = convert(draft, "html", policy=policy)
            self.assertEqual(
                result.text, f"ref[1] and again[1].{sep}[1] first{sep}- item"
            )
            self.assertTrue(result.html.endswith("<ul><li>item</li></ul></div>"))

    def test_mobile_table_body_limit(self):
        from mdto_messages import to_messages

        start = "| A | B |\n|---|---|\n| " + "😀" * 2042
        self.assertEqual(len(to_messages(start + " | |", "whatsapp").messages), 1)
        with self.assertRaisesRegex(ConversionError, "LIMIT"):
            to_messages(start + "x | |", "whatsapp")

    def test_api_body_limits(self):
        from mdto_messages import to_messages

        for s, target in [
            ("😀" * 876, "threema"),
            ("a" * 4097, "whatsapp"),
            ("x" * 7001, "viber"),
            ("a" * 32100, "google-chat"),
            ("a" * 24100, "teams"),
        ]:
            with self.assertRaisesRegex(ConversionError, "LIMIT"):
                to_messages(s, target)

    def test_document_and_message_rendering_need_no_html_serialization(self):
        from unittest.mock import patch

        from mdto_messages import to_messages
        from mdto_messages.core import _parse_document

        markdown = "Read [**news**](https://example.org?a=1&amp;b=2)."
        with patch("mdto_messages.core.serialize_html", side_effect=AssertionError):
            link = _parse_document(markdown).root.children[0].children[1]
            self.assertEqual(
                (link.kind, link.url), ("a", "https://example.org?a=1&b=2")
            )
            self.assertEqual(link.children[0].kind, "strong")
            self.assertEqual(
                to_messages(markdown, "telegram").messages[0]["text"], "Read news."
            )

    def test_public_contract(self):
        from typing import get_args

        from mdto_messages import DIAGNOSTICS, DiagnosticCode, to_messages

        self.assertEqual(set(get_args(DiagnosticCode)), set(DIAGNOSTICS))
        self.assertEqual(convert("x" * 64000, max_input_length=64000).text, "x" * 64000)
        with self.assertRaises(ConversionError) as raised:
            convert("😀", max_input_length=1)
        self.assertEqual(raised.exception.code, "LIMIT")
        self.assertIn("maximum is 1", str(raised.exception))
        for fn, args in [(convert, ("x", "WhatsApp")), (to_messages, ("x", "html"))]:
            with self.assertRaises(ConversionError) as raised:
                fn(*args)
            self.assertIn("whatsapp", str(raised.exception))
            self.assertIn(repr(args[1]), str(raised.exception))
        for limit in [True, 0, -1, 131073]:
            with self.assertRaises(ConversionError):
                convert("x", max_input_length=limit)
        self.assertNotIn("warnings", vars(convert("ready")))
        self.assertFalse(hasattr(to_messages("ready", "slack"), "warnings"))
        self.assertEqual(
            convert("[Müller](https://müller.de)", "html").html,
            '<p><a href="https://xn--mller-kva.de">Müller</a></p>',
        )
        self.assertEqual(
            convert("[Link](https://faß.de)").text, "Link (https://faß.de)"
        )
        self.assertIn("xn--", convert("[Link](https://müllеr.de)").text)  # Cyrillic е
        self.assertEqual(convert("2*3*4", "whatsapp").text, "2*3*4")
        self.assertEqual(convert("2*three*4", "whatsapp").text, "2_three_4")
        self.assertEqual(convert("`2*3*4`", "whatsapp").text, "`2*3*4`")
        for href in [
            "https://me@müller.de/x",
            "https://müller.de/%zz",
            "https://müller。de",
        ]:
            self.assertEqual(
                convert("[Link](" + href + ")").diagnostics[0]["code"], "LINK_OMITTED"
            )
