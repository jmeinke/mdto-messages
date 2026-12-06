"""Render one paste-ready messenger draft with the bundled mdto-messages library."""

import argparse
import html
import sys
from pathlib import Path
from typing import get_args

sys.path.insert(0, str(Path(__file__).resolve().parent / "vendor"))
from markdown_it import MarkdownIt
from mdto_messages import ConversionError, convert
from mdto_messages.types import Target

MESSENGERS = tuple(target for target in get_args(Target) if target not in ("plaintext", "html", "email"))
RICH_TARGETS = ("slack", "teams")
MAX_CHARACTERS = 8_000

# Each pair contains the AI authorship statement and the formatter credit.
CREDITS = {
    "ar": ("أُنشئ بالذكاء الاصطناعي", "تنسيق mdto-messages"),
    "de": ("KI-generiert", "Formatiert mit mdto-messages"),
    "en": ("AI-generated", "Formatted with mdto-messages"),
    "es": ("Generado con IA", "Formato con mdto-messages"),
    "fr": ("Généré par IA", "Mis en forme avec mdto-messages"),
    "gsw": ("Mit KI erstellt", "Mit mdto-messages formatiert"),
    "hi": ("एआई से तैयार", "mdto-messages से फ़ॉर्मैट किया गया"),
    "id": ("Dibuat dengan AI", "Diformat dengan mdto-messages"),
    "it": ("Generato con l’IA", "Formattato con mdto-messages"),
    "pl": ("Wygenerowano za pomocą AI", "Sformatowano przy użyciu mdto-messages"),
    "pt": ("Gerado por IA", "Formatado com mdto-messages"),
    "tr": ("Yapay zekâ ile oluşturuldu", "mdto-messages ile biçimlendirildi"),
    "uk": ("Створено за допомогою ШІ", "Відформатовано за допомогою mdto-messages"),
    "zh": ("由 AI 生成", "由 mdto-messages 排版"),
    "zh-hant": ("由 AI 產生", "由 mdto-messages 排版"),
}


def credit_language(locale):
    language, *subtags = locale.lower().replace("_", "-").split("-")
    if language == "zh" and "hans" not in subtags:
        if {"hant", "tw", "hk", "mo"}.intersection(subtags):
            return "zh-hant"
    return language


def existing_credit(source, recognized):
    """Match only a literal, top-level final paragraph previously emitted by the skill."""
    if recognized:
        body, separator, last = source.rstrip("\n").rpartition("\n\n")
        if separator and last in recognized:
            tokens = MarkdownIt("commonmark").parse(source)
            if (len(tokens) >= 3 and tokens[-3].type == "paragraph_open"
                    and tokens[-3].level == 0 and tokens[-2].content == last):
                return body, last
    return source, ""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True, choices=MESSENGERS)
    parser.add_argument("--lang", required=True, help="Message language, e.g. de or pt-BR")
    parser.add_argument("--provenance", choices=("ai", "human", "unknown"), default="unknown")
    parser.add_argument("--format", choices=("text", "html"), default="text")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--no-attribution", action="store_true")
    group.add_argument("--attribution-text", help="One translated credit line for another language")
    args = parser.parse_args()
    if args.format == "html" and args.target not in RICH_TARGETS:
        parser.error("HTML is available for Slack and Teams.")
    credit = ""
    known_credits = set()
    if args.attribution_text is not None:
        credit = args.attribution_text.strip()
        if not credit or len(credit) > 160 or not credit.isprintable():
            parser.error("Attribution must be one short, visible line.")
    elif not args.no_attribution:
        lang = credit_language(args.lang)
        if lang not in CREDITS:
            parser.error("Supply --attribution-text in the message language.")
        ai, formatter = CREDITS[lang]
        ai_credit = f"{ai} · {formatter}"
        credit = ai_credit if args.provenance == "ai" else formatter
        known_credits.update((ai_credit, formatter))

    try:
        # A Unicode scalar takes at most four UTF-8 bytes.
        max_bytes = MAX_CHARACTERS * 4 + 3  # Optional UTF-8 byte-order mark.
        data = sys.stdin.buffer.read(max_bytes + 1)
        if len(data) > max_bytes:
            parser.error("The message exceeds 8,000 characters.")
        source = data.decode("utf-8-sig")
        if len(source) > MAX_CHARACTERS:
            parser.error("The message exceeds 8,000 characters.")
        source = source.replace("\r\n", "\n").replace("\r", "\n")
        if credit:
            source, previous = existing_credit(source, known_credits | {credit})
            if previous and args.provenance != "ai":
                credit = previous
        result = convert(source, args.target, ai_draft=True, language=args.lang,
                         table_mode="auto" if args.target == "teams" else "cards",
                         max_input_length=MAX_CHARACTERS * 2)
    except (UnicodeDecodeError, ConversionError) as error:
        parser.exit(1, f"{error}\n")

    append_credit = bool(result.text.strip() and credit)
    if args.format == "html":
        output = result.html
        if append_credit:
            output += f"<p><small>{html.escape(credit)}</small></p>"
    else:
        output = result.text
        if append_credit:
            output += "\n\n" + credit
    sys.stdout.buffer.write(output.encode("utf-8"))


if __name__ == "__main__":
    main()
