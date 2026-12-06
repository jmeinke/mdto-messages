"""Render one paste-ready messenger draft with the bundled mdto-messages library."""

import argparse
import html
import json
import os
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

# AI and neutral credit prefixes in the message language.
CREDITS = {
    "ar": ("أُنشئ بالذكاء الاصطناعي · المهارة:", "نُسّق باستخدام المهارة:"),
    "de": ("KI-generiert · Skill:", "Formatiert mit dem Skill:"),
    "en": ("AI-generated · Skill:", "Formatted with the skill:"),
    "es": ("Generado con IA · Skill:", "Formateado con el skill:"),
    "fr": ("Généré par IA · Skill :", "Mis en forme avec le skill :"),
    "gsw": ("Mit KI erstellt · Skill:", "Mit em Skill formatiert:"),
    "hi": ("एआई से तैयार · स्किल:", "इस स्किल से फ़ॉर्मैट किया गया:"),
    "id": ("Dibuat dengan AI · Skill:", "Diformat dengan skill:"),
    "it": ("Generato con l’IA · Skill:", "Formattato con la skill:"),
    "pl": ("Wygenerowano za pomocą AI · Skill:", "Sformatowano za pomocą skilla:"),
    "pt": ("Gerado por IA · Skill:", "Formatado com o skill:"),
    "tr": ("Yapay zekâ ile oluşturuldu · Beceri:", "Bu beceriyle biçimlendirildi:"),
    "uk": ("Створено за допомогою ШІ · Навичка:", "Відформатовано за допомогою навички:"),
    "zh": ("由 AI 生成 · 技能：", "使用此技能排版："),
    "zh-hant": ("由 AI 產生 · 技能：", "使用此技能排版："),
}

# mdtochat.com serves English at /skill and Portuguese at /pt-br/skill.
GUIDE_PREFIX = {lang: f"/{lang}" for lang in ("de", "es", "fr", "gsw", "id", "it", "pl", "uk")}
GUIDE_PREFIX["pt"] = "/pt-br"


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
        # Telegram uses double underscores for italics in a composer draft; other
        # marker-based messengers use one. Compare the entire original paragraph.
        for marker in ("", "_", "__"):
            plain = last.removeprefix(marker).removesuffix(marker) if marker else last
            if separator and plain in recognized and last == marker + plain + marker:
                tokens = MarkdownIt("commonmark").parse(source)
                if (len(tokens) >= 3 and tokens[-3].type == "paragraph_open"
                        and tokens[-3].level == 0 and tokens[-2].content == last):
                    return body, plain
    return source, ""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True, choices=MESSENGERS)
    parser.add_argument("--lang", required=True, help="Message language, e.g. de or pt-BR")
    parser.add_argument("--provenance", choices=("ai", "human", "unknown"), default="unknown")
    parser.add_argument("--format", choices=("text", "html"), default="text")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--no-attribution", action="store_true")
    group.add_argument("--attribution-text", help="Translated credit prefix, before the guide address")
    args = parser.parse_args()
    if args.format == "html" and args.target not in RICH_TARGETS:
        parser.error("HTML is available for Slack and Teams.")
    preference = os.environ.get("MDTO_ATTRIBUTION")
    if args.no_attribution:
        add_credit = False
    elif preference is None:
        add_credit = json.loads(Path(__file__).with_name("attribution-default.json").read_text(encoding="ascii"))
    elif preference in ("0", "1"):
        add_credit = preference == "1"
    else:
        parser.error("MDTO_ATTRIBUTION must be 0 or 1.")
    credit = ""
    known_credits = set()
    lang = credit_language(args.lang)
    if add_credit or lang in CREDITS:
        guide = f"mdtochat[.]com{GUIDE_PREFIX.get(lang, '')}/skill"
        if add_credit and args.attribution_text is not None:
            prefix = args.attribution_text.strip()
            if (not prefix or len(prefix) > 160 or not prefix.isprintable()
                    or any(c in prefix for c in "./@。．｡")):
                parser.error("Attribution must be one short, visible prefix without a link.")
            credit = f"{prefix} {guide}"
        else:
            if lang not in CREDITS:
                parser.error("Supply --attribution-text in the message language.")
            ai_prefix, formatter_prefix = CREDITS[lang]
            ai_credit = f"{ai_prefix} {guide}"
            formatter = f"{formatter_prefix} {guide}"
            if add_credit:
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
        if known_credits or credit:
            source, previous = existing_credit(source, known_credits | ({credit} if credit else set()))
            if previous and (not add_credit or args.provenance != "ai"):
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
            output += f"<p><small><em>{html.escape(credit)}</em></small></p>"
    else:
        output = result.text
        if append_credit:
            # Let the renderer choose the usual composer markers or plain fallback.
            # Substitute credit text afterwards so custom translations are literal.
            style = convert("*CREDIT*", args.target).text
            output += "\n\n" + style.replace("CREDIT", credit)
    sys.stdout.buffer.write(output.encode("utf-8"))


if __name__ == "__main__":
    main()
