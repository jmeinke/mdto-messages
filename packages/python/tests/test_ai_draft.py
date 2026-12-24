"""Opt-in AI draft and table modes. All inputs are synthetic receipts."""

import dataclasses
import time
import unittest

from mdto_messages import ConversionError, DraftResult, Result, convert, to_messages

RECEIPT_TABLE = "| Item | Qty |\n|:-----|----:|\n| Tea | 2 |\n| Scone | |"


def draft(markdown, target="plaintext", **options):
    return convert(markdown, target, ai_draft=True, **options)


def codes(result):
    return [d["code"] for d in result.diagnostics]


class Defaults(unittest.TestCase):
    def test_default_result_shape_is_unchanged(self):
        result = convert("Total $5 and $10 https://shop.example/?utm_source=x")
        self.assertIs(type(result), Result)
        self.assertEqual(
            list(dataclasses.asdict(result)), ["target", "text", "html", "diagnostics"]
        )
        self.assertIsNone(result.has_table)
        self.assertEqual(
            result.text, "Total $5 and $10 https://shop.example/?utm_source=x"
        )

    def test_default_output_ignores_draft_syntax(self):
        self.assertEqual(convert("$x^2$ 【4†source】").text, "$x^2$ 【4†source】")
        self.assertEqual(convert("1. a\n10. b").text, "1. a\n2. b")

    def test_opt_in_returns_draft_result(self):
        for options in ({"ai_draft": True}, {"table_mode": "cards"}):
            with self.subTest(options=options):
                result = convert("Receipt", **options)
                self.assertIsInstance(result, DraftResult)
                self.assertIs(result.has_table, False)
                self.assertIn("has_table", dataclasses.asdict(result))

    def test_explicit_defaults_return_plain_result(self):
        result = convert("Receipt", ai_draft=False, table_mode="auto")
        self.assertIs(type(result), Result)


class Validation(unittest.TestCase):
    def test_invalid_options(self):
        for options in (
            {"ai_draft": "yes"},
            {"ai_draft": 1},
            {"ai_draft": None},
            {"table_mode": "grid"},
            {"table_mode": None},
        ):
            with self.subTest(options=options):
                with self.assertRaises(ConversionError) as error:
                    convert("Receipt", **options)
                self.assertEqual(error.exception.code, "INVALID_INPUT")

    def test_message_bodies_reject_new_opt_ins(self):
        for options in ({"ai_draft": True}, {"table_mode": "code"}):
            with self.subTest(options=options):
                with self.assertRaises(ConversionError) as error:
                    to_messages("Receipt", "slack", **options)
                self.assertEqual(error.exception.code, "INVALID_INPUT")
        self.assertEqual(len(to_messages("Receipt", "slack").messages), 1)

    def test_input_limits_still_apply(self):
        with self.assertRaises(ConversionError) as error:
            draft("x" * 11, max_input_length=10)
        self.assertEqual(error.exception.code, "LIMIT")


class HasTable(unittest.TestCase):
    def test_real_table_only(self):
        self.assertIs(draft(RECEIPT_TABLE).has_table, True)
        self.assertIs(convert(RECEIPT_TABLE, table_mode="code").has_table, True)
        self.assertIs(draft("`| Item |`").has_table, False)

    def test_malformed_table_stays_verbatim(self):
        source = "| Item | Qty |\n| Tea | 2 |"
        result = convert(source, table_mode="cards")
        self.assertIs(result.has_table, False)
        self.assertEqual(result.text, source)


class Math(unittest.TestCase):
    def test_simple_expressions(self):
        cases = {
            r"\(e \approx 2{,}71828\)": "e ≈ 2,71828",
            r"$\lfloor n/e \rfloor$": "⌊n/e⌋",
            r"$x/\frac{1}{20}^2$": "x/(1/20)²",
            r"$\xrightarrow{n \to \infty}$": "—[n → ∞]→",
            "$x^2$ and $x \\to y \\approx 2$": "x² and x → y ≈ 2",
            "\\(x_1 + x_{12}\\)": "x₁ + x₁₂",
            "\\[a^{10}\\]": "a¹⁰",
            "$$\nE = mc^2\n$$": "E = mc²",
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(draft(source).text, expected)

    def test_unknown_math_is_literal_with_delimiters(self):
        for source in (
            r"$$\int_0^1 \unknown{x} \, dx$$",
            r"$\frac{a+b}{}$",
            r"$\xrightarrow{\sqrt{}}$",
            "$2{,}x$",
            "$a^$",
            r"\(x^{y\)",
            "\\[{a}\\]",
        ):
            with self.subTest(source=source):
                self.assertEqual(draft(source).text, source)

    def test_long_signed_url_is_not_shortened(self):
        url = (
            "https://example.org/a?utm_source=assistant&part="
            + "a" * 2400
            + "&sig=exact_"
        )
        result = draft(url, "email")
        self.assertEqual(result.text, url)
        self.assertIn('href="' + url.replace("&", "&amp;") + '"', result.html)

    def test_not_math(self):
        cases = {
            "Coffee $5 and tea $10": "Coffee $5 and tea $10",
            "2*3*4": "2*3*4",
            "Escaped \\$x\\$": "Escaped $x$",
            "Brace {x} stays": "Brace {x} stays",
            "Pay https://shop.example/$a$ now": "Pay https://shop.example/$a$ now",
            "Paid $5,$6 total": "Paid $5,$6 total",
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(draft(source).text, expected)

    def test_code_is_never_math(self):
        self.assertEqual(draft("`$x^2$`", "whatsapp").text, "`$x^2$`")
        self.assertEqual(draft("```\n$x^2$\n```").text, "$x^2$")
        self.assertEqual(draft("$a `b` c$").text, "$a b c$")

    def test_html_output_escapes_literal_math(self):
        self.assertEqual(draft("$a<b$", "html").html, "<p>a&lt;b</p>")
        self.assertEqual(
            draft("$\\frac{<b>}{2}$", "html").html,
            "<p>$\\frac{&lt;b&gt;}{2}$</p>",
        )

    def test_repeated_delimiters_stay_fast(self):
        for source in ("$1" * 16000, "$a\\$" * 8000, "\\(" * 16000, "$$" * 16000):
            with self.subTest(source=source[:6]):
                started = time.perf_counter()
                draft(source)
                self.assertLess(time.perf_counter() - started, 2)


class ChatCode(unittest.TestCase):
    def test_inline_code_with_backticks_uses_triple_fence(self):
        for target in ("whatsapp", "google-chat"):
            with self.subTest(target=target):
                result = draft("Run `` a`b `` now", target)
                self.assertEqual(result.text, "Run ```a`b``` now")
                self.assertEqual(codes(result), [])

    def test_block_code_is_newline_delimited(self):
        source = "```\nprint('receipt')\n```"
        for target in ("whatsapp", "google-chat", "telegram"):
            with self.subTest(target=target):
                self.assertEqual(
                    draft(source, target).text, "```\nprint('receipt')\n```"
                )

    def test_triple_fence_content_becomes_indented_literal(self):
        result = draft("````\na ``` b\n\nc `d`\n````", "whatsapp")
        self.assertEqual(result.text, "    a ``` b\n    \n    c `d`")
        self.assertEqual(codes(result), ["FORMAT_AS_TEXT"])

    def test_inline_code_with_triple_fence_stays_literal(self):
        result = draft("Use ```` a```b ```` here", "google-chat")
        self.assertEqual(result.text, "Use a```b here")
        self.assertEqual(codes(result), ["FORMAT_AS_TEXT"])

    def test_heading_with_bold_child_keeps_inner_bold_only(self):
        result = draft("# **Total** paid", "whatsapp")
        self.assertEqual(result.text, "*Total* paid")
        self.assertEqual(draft("# Total", "whatsapp").text, "*Total*")


class Citations(unittest.TestCase):
    def test_legacy_citation_marker(self):
        self.assertEqual(draft("Paid【4†source】.").text, "Paid[4].")
        self.assertEqual(draft("Paid【12:3†receipt.pdf】").text, "Paid[12]")

    def test_markdown_footnotes_are_preserved(self):
        result = draft("Paid[^1]\n\n[^1]: Synthetic receipt.")
        self.assertEqual(result.text, "Paid[1]\n\n[1] Synthetic receipt.")

    def test_citation_in_code_is_untouched(self):
        self.assertEqual(draft("`【4†source】`", "whatsapp").text, "`【4†source】`")


class Tracking(unittest.TestCase):
    def test_link_keeps_functional_query_and_fragment(self):
        result = draft("[Receipt](https://shop.example/r?utm_source=x&id=7#total)")
        self.assertEqual(result.text, "Receipt (https://shop.example/r?id=7#total)")

    def test_order_and_encoding_are_kept(self):
        result = draft("https://shop.example/r?b=%20x&utm_medium=y&a=1&UTM_CAMPAIGN=z")
        self.assertEqual(result.text, "https://shop.example/r?b=%20x&a=1")

    def test_all_tracking_keys_removed_drops_question_mark(self):
        result = draft("<https://shop.example/r?utm_source=x&utm_id=2#f>")
        self.assertEqual(result.text, "https://shop.example/r#f")

    def test_signed_or_uncertain_urls_are_preserved(self):
        for url in (
            "https://s3.example/o?X-Amz-Signature=ab&utm_source=x",
            "https://storage.example/o?X-Goog-Credential=c&utm_source=x",
            "https://shop.example/r?sig=AB&utm_source=x",
            "https://shop.example/r?token=t&utm_source=x",
            "https://shop.example/r?api_key=k&utm_source=x",
            "https://shop.example/r?a=b=c&utm_source=x",
            "https://shop.example/r?a=1;utm_source=x",
            "https://shop.example/r?a%5B%5D=1&utm_source=x",
            "https://shop.example/r?a=1&&utm_source=x",
        ):
            with self.subTest(url=url):
                self.assertEqual(draft(url).text, url)
                self.assertEqual(draft(f"[R]({url})").text, f"R ({url})")

    def test_code_and_raw_html_are_untouched(self):
        url = "https://shop.example/r?utm_source=x"
        self.assertEqual(draft(f"`{url}`", "whatsapp").text, f"`{url}`")
        result = draft(f'<a href="{url}">R</a>', "html")
        self.assertEqual(result.html, f'<p>&lt;a href="{url}"&gt;R&lt;/a&gt;</p>')
        self.assertEqual(codes(result), ["RAW_HTML_LITERAL"])

    def test_unmatched_closing_punctuation_is_not_part_of_url(self):
        result = draft(
            "See (https://shop.example/r?utm_source=x). "
            "Wiki https://wiki.example/A_(b)?utm_term=q!"
        )
        self.assertEqual(
            result.text,
            "See (https://shop.example/r). Wiki https://wiki.example/A_(b)!",
        )

    def test_unsafe_links_are_not_rewritten(self):
        result = draft("[R](javascript:alert(1)?utm_source=x)", "html")
        self.assertEqual(result.html, "<p>R</p>")
        self.assertEqual(codes(result), ["LINK_OMITTED"])


class Email(unittest.TestCase):
    def test_bare_urls_become_links(self):
        result = draft("Pay at https://pay.example/i?utm_campaign=q&n=1.", "email")
        self.assertEqual(
            result.html,
            '<p>Pay at <a href="https://pay.example/i?n=1">'
            "https://pay.example/i?n=1</a>.</p>",
        )

    def test_unsafe_bare_url_is_text(self):
        result = draft("Pay https://pay.example/a%zz?utm_source=x now", "email")
        self.assertEqual(
            result.html, "<p>Pay https://pay.example/a%zz?utm_source=x now</p>"
        )

    def test_footnote_label_inside_first_paragraph(self):
        result = draft("Paid[^1]\n\n[^1]: Synthetic receipt.", "email")
        self.assertIn("<div><p>[1] Synthetic receipt.</p></div>", result.html)

    def test_native_table_has_fixed_inline_styles(self):
        result = draft(RECEIPT_TABLE, "email")
        cell = "border:1px solid #d0d7de;padding:6px 10px;text-align:"
        self.assertTrue(
            result.html.startswith('<table style="border-collapse:collapse">')
        )
        self.assertIn(f'<th style="{cell}left">Item</th>', result.html)
        self.assertIn(f'<td style="{cell}right">2</td>', result.html)
        self.assertEqual(codes(result), [])

    def test_cell_content_cannot_inject_styles(self):
        import re

        result = draft('| A |\n|:-:|\n| x" style="color:red |', "email")
        cell = "border:1px solid #d0d7de;padding:6px 10px;text-align:center"
        self.assertEqual(
            set(re.findall(r"<[a-z]+ style=\"([^\"]*)\">", result.html)),
            {"border-collapse:collapse", cell},
        )
        self.assertIn(f'<td style="{cell}">x" style="color:red</td>', result.html)

    def test_html_target_has_no_inline_styles(self):
        self.assertNotIn("style=", draft(RECEIPT_TABLE, "html").html)


class Tables(unittest.TestCase):
    def test_auto_text_fallback_uses_em_dash(self):
        result = draft(RECEIPT_TABLE)
        self.assertEqual(result.text, "Item: Tea\nQty: 2\n\nItem: Scone\nQty: —")
        self.assertEqual(codes(result), ["TABLE_AS_ROWS"])

    def test_header_only_table(self):
        result = draft("| Item | Qty |\n|---|---|")
        self.assertEqual(result.text, "Item: —\nQty: —")

    def test_cards_mode(self):
        cases = {
            "plaintext": "Item: Tea\nQty: 2\n\nItem: Scone\nQty: —",
            "whatsapp": "Item: Tea\nQty: 2\n\nItem: Scone\nQty: —",
        }
        for target, expected in cases.items():
            with self.subTest(target=target):
                result = convert(RECEIPT_TABLE, target, table_mode="cards")
                self.assertEqual(result.text, expected)
                self.assertEqual(codes(result), ["TABLE_AS_ROWS"])

    def test_cards_mode_rich_html(self):
        result = convert(
            "| Item | Link |\n|---|---|\n| Tea | [R](https://shop.example) |",
            "email",
            table_mode="cards",
        )
        self.assertEqual(
            result.html,
            '<p>Item: Tea<br>Link: <a href="https://shop.example">R</a></p>',
        )
        self.assertEqual(codes(result), ["TABLE_AS_ROWS"])

    def test_code_mode(self):
        lines = "Item | Qty\nTea | 2\nScone | —"
        cases = {
            "plaintext": (lines, None),
            "threema": (lines, None),
            "whatsapp": ("```\n" + lines + "\n```", None),
            "discord": ("```\n" + lines + "\n```", None),
            "html": (lines, "<pre><code>" + lines + "</code></pre>"),
            "email": (lines, "<pre><code>" + lines + "</code></pre>"),
        }
        for target, (text, html) in cases.items():
            with self.subTest(target=target):
                result = convert(RECEIPT_TABLE, target, table_mode="code")
                self.assertEqual((result.text, result.html), (text, html))
                expected = (
                    ["FORMAT_AS_TEXT", "TABLE_AS_ROWS"]
                    if target in {"plaintext", "threema"}
                    else ["TABLE_AS_ROWS"]
                )
                self.assertEqual(codes(result), expected)

    def test_code_mode_with_fence_in_cell_is_indented(self):
        result = convert("| A |\n|---|\n| `` x```y `` |", "whatsapp", table_mode="code")
        self.assertEqual(result.text, "    A\n    x```y")
        self.assertEqual(codes(result), ["FORMAT_AS_TEXT", "TABLE_AS_ROWS"])

    def test_strict_policy_rejects_table_conversion(self):
        with self.assertRaises(ConversionError) as error:
            convert(RECEIPT_TABLE, "email", table_mode="code", policy="strict")
        self.assertEqual(error.exception.code, "LOSS")


class Structure(unittest.TestCase):
    def test_authored_ordered_numbers(self):
        self.assertEqual(draft("1. First\n10. Tenth").text, "1. First\n10. Tenth")
        self.assertEqual(draft("3. a\n4. b").text, "3. a\n4. b")

    def test_nested_quote_depth_in_plain_text(self):
        result = draft("> Paid\n>\n> > Refunded")
        self.assertEqual(result.text, "> Paid\n> \n> > Refunded")
        self.assertEqual(codes(result), ["FORMAT_AS_TEXT"])

    def test_callouts(self):
        cases = {
            "> [!NOTE]\n> Keep the receipt.": "> Note: Keep the receipt.",
            "> [!warning] Card declined": "> Warning: Card declined",
            "> [!TIP]\n>\n> Pay early.": "> Tip:\n> \n> Pay early.",
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(draft(source).text, expected)

    def test_callout_in_html(self):
        result = draft("> [!NOTE]\n> Keep the receipt.", "html")
        self.assertEqual(
            result.html, "<blockquote><p>Note: Keep the receipt.</p></blockquote>"
        )

    def test_callout_requires_quote_and_literal_marker(self):
        self.assertEqual(draft("[!NOTE] text").text, "[!NOTE] text")
        self.assertEqual(draft("> `[!NOTE]` text").text, "> [!NOTE] text")

    def test_redundant_link_parentheses(self):
        result = draft(
            "Paid ([Receipt](https://shop.example/r)) "
            "and (see [Receipt](https://shop.example/r))"
        )
        self.assertEqual(
            result.text,
            "Paid Receipt (https://shop.example/r) "
            "and (see Receipt (https://shop.example/r))",
        )

    def test_rich_targets_keep_parentheses(self):
        result = draft("Paid ([Receipt](https://shop.example/r))", "html")
        self.assertEqual(
            result.html, '<p>Paid (<a href="https://shop.example/r">Receipt</a>)</p>'
        )


if __name__ == "__main__":
    unittest.main()
