"""Render one paste-ready messenger draft with the bundled mdto-messages library."""

import argparse
import html
import sys
import unicodedata
from pathlib import Path
from typing import get_args

sys.path.insert(0, str(Path(__file__).resolve().parent / "vendor"))
from markdown_it import MarkdownIt
from mdto_messages import ConversionError, convert
from mdto_messages.types import Target

MESSENGERS = tuple(target for target in get_args(Target) if target not in ("plaintext", "html", "email"))
RICH_TARGETS = ("slack", "teams")
MAX_CHARACTERS = 8_000

# AI and neutral prefixes, followed by the spoken domain separator.
CREDITS = {
    "ar": ("أُنشئ بالذكاء الاصطناعي · المهارة:", "نُسّق باستخدام المهارة:", "نقطة"),
    "de": ("KI-generiert · Skill:", "Formatiert mit dem Skill:", "Punkt"),
    "en": ("AI-generated · Skill:", "Formatted with the skill:", "dot"),
    "es": ("Generado con IA · Skill:", "Formateado con el skill:", "punto"),
    "fr": ("Généré par IA · Skill :", "Mis en forme avec le skill :", "point"),
    "gsw": ("Mit KI erstellt · Skill:", "Mit em Skill formatiert:", "Punkt"),
    "hi": ("एआई से तैयार · स्किल:", "इस स्किल से फ़ॉर्मैट किया गया:", "डॉट"),
    "id": ("Dibuat dengan AI · Skill:", "Diformat dengan skill:", "titik"),
    "it": ("Generato con l’IA · Skill:", "Formattato con la skill:", "punto"),
    "pl": ("Wygenerowano za pomocą AI · Skill:", "Sformatowano za pomocą skilla:", "kropka"),
    "pt": ("Gerado por IA · Skill:", "Formatado com o skill:", "ponto"),
    "tr": ("Yapay zekâ ile oluşturuldu · Beceri:", "Bu beceriyle biçimlendirildi:", "nokta"),
    "uk": ("Створено за допомогою ШІ · Навичка:", "Відформатовано за допомогою навички:", "крапка"),
    "zh": ("由 AI 生成 · 技能：", "使用此技能排版：", "点"),
    "zh-hant": ("由 AI 產生 · 技能：", "使用此技能排版：", "點"),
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
    parser.add_argument("--dot-word", help="Spoken domain separator for a translated credit prefix")
    args = parser.parse_args()
    if args.format == "html" and args.target not in RICH_TARGETS:
        parser.error("HTML is available for Slack and Teams.")
    credit = ""
    known_credits = set()
    if args.dot_word is not None and args.attribution_text is None:
        parser.error("--dot-word requires --attribution-text.")
    lang = credit_language(args.lang)
    if not args.no_attribution or lang in CREDITS:
        if lang not in CREDITS and (args.attribution_text is None or args.dot_word is None):
            parser.error("Supply --attribution-text and --dot-word in the message language.")
        ai_prefix, formatter_prefix, dot = CREDITS.get(lang, CREDITS["en"])
        if args.dot_word is not None:
            dot = args.dot_word.strip()
            if not 0 < len(dot) <= 32 or not all(unicodedata.category(c)[0] in "LM" for c in dot):
                parser.error("The spoken domain separator must be a word.")
        guide = f"mdtochat {dot} com{GUIDE_PREFIX.get(lang, '')}/skill"
        if args.attribution_text is not None:
            prefix = args.attribution_text.strip()
            if (not prefix or len(prefix) > 160 or not prefix.isprintable()
                    or any(c in prefix for c in "./@。．｡")):
                parser.error("Attribution must be one short, visible prefix without a link.")
            credit = f"{prefix} {guide}"
        else:
            ai_credit = f"{ai_prefix} {guide}"
            formatter = f"{formatter_prefix} {guide}"
            if not args.no_attribution:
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
            if previous and (args.no_attribution or args.provenance != "ai"):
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
