"""Offline Markdown conversion. All mutable state belongs to a single call."""

import re
import unicodedata
from dataclasses import dataclass
from typing import Literal, cast, get_args

import idna
from markdown_it import MarkdownIt
from markdown_it.tree import SyntaxTreeNode
from mdit_py_plugins.footnote import footnote_plugin

from . import _draft
from ._document import (
    _Document,
    _Node,
    html_units,
    normalize_nodes,
    serialize_html,
    text_nodes,
)
from .diagnostics import DIAGNOSTICS
from .types import Diagnostic, DiagnosticCode, Policy, Target


class ConversionError(ValueError):
    """Conversion failed. Inspect code to handle errors programmatically."""

    def __init__(self, code: str, detail: str | None = None):
        self.code = code
        defaults = {
            "INVALID_INPUT": "Expected valid Unicode Markdown and supported conversion options.",
            "LIMIT": "A conversion resource limit or message size limit was exceeded.",
            "LOSS": "The selected target would lose formatting under strict policy.",
            "UNKNOWN_TARGET": "The requested target is unsupported.",
        }
        super().__init__(f"{code}: {detail or defaults[code]}")


def _diagnostics(codes: list[str]) -> tuple[Diagnostic, ...]:
    return tuple(
        Diagnostic(
            code=cast(DiagnosticCode, code),
            severity=cast(Literal["warning"], DIAGNOSTICS[code]["severity"]),
            action=DIAGNOSTICS[code]["action"],
        )
        for code in dict.fromkeys(codes)
    )


@dataclass(frozen=True)
class Result:
    target: Target
    text: str
    html: str | None
    diagnostics: tuple[Diagnostic, ...]

    @property
    def format(self) -> str:
        return (
            "html"
            if self.html is not None
            else "text"
            if self.target in ("plaintext", "signal")
            else "markers"
        )

    @property
    def has_table(self) -> bool | None:
        """None unless ai_draft or a non-auto table_mode was requested.

        A property rather than a field, so dataclasses.asdict(Result) is unchanged.
        """
        return None


TableMode = Literal["auto", "cards", "code"]


@dataclass(frozen=True)
class DraftResult(Result):
    """Result of an opted-in conversion (ai_draft or a non-auto table_mode).

    has_table is True when the parsed document contains a real Markdown table.
    Default conversions keep returning a plain Result, so its fields and
    dataclasses.asdict() output stay unchanged.
    """

    has_table: bool = False


def _validate_options(ai_draft: object, table_mode: object) -> None:
    if type(ai_draft) is not bool:
        raise ConversionError("INVALID_INPUT", "ai_draft must be a boolean.")
    if not isinstance(table_mode, str) or table_mode not in get_args(TableMode):
        raise ConversionError(
            "INVALID_INPUT", "Expected table_mode auto, cards or code."
        )


@dataclass(frozen=True)
class Fragment:
    text: str
    nodes: list[_Node]
    # Terminal URL, including any following sentence punctuation.
    trailing_web_url: str = ""
    starts_with_web_url: bool = False
    # A link rendered as "label (url)" in a plain text target.
    parenthesized_link: bool = False
    rendered_task: bool = False

    @property
    def html_units(self) -> int:
        return html_units(self.nodes)

    @property
    def html(self) -> str:
        return serialize_html(self.nodes)


_SENTENCE_END = ".,!?;:)]}"


def _is_space(ch: str) -> bool:
    return ch.isspace() or ch == "\ufeff"


def _join_fragments(parts: list[Fragment], sep: str) -> tuple[str, str, bool]:
    # In "[one](url).[two](url)", the period is a whole text token. Look
    # beyond that token to decide whether it actually ends a sentence.
    followed_by_text = [False] * len(parts)
    continuation = False
    for i in reversed(range(len(parts))):
        followed_by_text[i] = continuation and not sep
        rest = parts[i].text.lstrip(_SENTENCE_END)
        if rest:
            continuation = not _is_space(rest[0])
        elif sep:
            continuation = False

    pieces = []
    trailing_web_url = ""
    starts_with_web_url = False
    for i, part in enumerate(parts):
        if i and sep:
            pieces.append(sep)
            trailing_web_url = ""
        if not part.text:
            continue
        if not pieces:
            starts_with_web_url = part.starts_with_web_url
        rest = part.text.lstrip(_SENTENCE_END)
        split = bool(rest and not _is_space(rest[0])) if rest else followed_by_text[i]
        if trailing_web_url and split:
            pieces.append(" ")
        elif part.starts_with_web_url and pieces:
            prev = pieces[-1][-1]
            if not _is_space(prev) and prev not in "([{":
                pieces.append(" ")
        pieces.append(part.text)
        if trailing_web_url and not rest and not split:
            trailing_web_url += part.text
        else:
            trailing_web_url = part.trailing_web_url
    return "".join(pieces), trailing_web_url, starts_with_web_url


def _style_text(text: str, marker: str, trailing_web_url: str) -> str:
    if not trailing_web_url:
        return marker + text + marker
    prefix = text.removesuffix(trailing_web_url)
    end = len(prefix)
    while end and _is_space(prefix[end - 1]):
        end -= 1
    if not end:
        return text
    gap = prefix[end:] or " "
    return marker + prefix[:end] + marker + gap + trailing_web_url


def _literal(text: str) -> Fragment:
    return Fragment(text, text_nodes(text))


_ASCII_LOWER = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")


_ABSOLUTE_LINK = re.compile(
    r"(?:https?://[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*(?::[0-9]{1,5})?(?:[/?#][^\s]*)?|mailto:[A-Za-z0-9.!#$%&'*+=?^_{}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*(?:\?[^\s]*)?)",
    re.IGNORECASE | re.ASCII,
)


def _allowed(url: str) -> bool:
    return bool(_ABSOLUTE_LINK.fullmatch(url)) and not re.search(
        r'[%](?![a-fA-F0-9]{2})|[\s\\<>"\x00-\x1f\x7f-\x9f\ufeff]', url
    )


def _normalize_link(url: str) -> str | None:
    if _allowed(url):
        return url
    # Only replace an international hostname. Never repair malformed ASCII URLs.
    match = re.fullmatch(
        r"(https?://)([^:/?#]+)(:[0-9]{1,5})?([/?#].*)?",
        url,
        flags=re.IGNORECASE | re.ASCII,
    )
    if (
        not match
        or match[2].isascii()
        or re.search(r'[\s\\<>"\x00-\x1f\x7f-\x9f\ufeff]', url)
    ):
        return None
    if any(
        ch not in ".-" and unicodedata.category(ch)[0] not in "LNM" for ch in match[2]
    ):
        return None
    try:
        host = idna.encode(
            match[2], uts46=True, std3_rules=True, transitional=False
        ).decode("ascii")
    except idna.IDNAError:
        return None
    normalized = match[1] + host + (match[3] or "") + (match[4] or "")
    return normalized if _allowed(normalized) else None


def _display_link(authored: str, normalized: str) -> str:
    if authored == normalized:
        return normalized
    match = re.match(r"(https?://)([^:/?#]+)(.*)", authored, re.IGNORECASE | re.ASCII)
    if not match:
        return normalized
    hostname = unicodedata.normalize("NFC", match[2])
    if all(
        (ch.isascii() and (ch.isalnum() or ch in ".-"))
        or (
            ch.isalpha()
            and (0x00C0 <= ord(ch) <= 0x024F or 0x1E00 <= ord(ch) <= 0x1EFF)
        )
        for ch in hostname
    ):
        return match[1] + hostname + match[3]
    return normalized


def _numeric_emphasis(nodes: list[SyntaxTreeNode], index: int) -> bool:
    n = nodes[index]
    if not (0 < index < len(nodes) - 1 and n.type == "em" and n.markup == "*"):
        return False
    left, right = nodes[index - 1], nodes[index + 1]
    return (
        left.type == right.type == "text"
        and re.search(r"[0-9]$", left.content) is not None
        and re.match(r"[0-9]", right.content) is not None
        and len(n.children) == 1
        and n.children[0].type == "text"
        and re.fullmatch(r"[0-9]+", n.children[0].content) is not None
    )


def _has_link(nodes: list[_Node]) -> bool:
    return any(n.kind == "a" or _has_link(n.children) for n in nodes)


def _unknown_target(value: object, targets: tuple[str, ...]) -> ConversionError:
    label = (
        f" {value!r}"
        if isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,40}", value)
        else ""
    )
    return ConversionError(
        "UNKNOWN_TARGET",
        f"Unknown target{label}. Expected one of: " + ", ".join(targets),
    )


_RICH_TARGETS = ("html", "email", "teams", "slack")


def _validate(
    markdown: str, target: Target, policy: Policy, max_input_length: int
) -> int:
    if not isinstance(markdown, str):
        raise ConversionError("INVALID_INPUT", "Expected a Unicode string.")
    if target not in get_args(Target):
        raise _unknown_target(target, get_args(Target))
    if policy not in get_args(Policy):
        raise ConversionError(
            "INVALID_INPUT", "Expected policy readable, compact or strict."
        )
    if type(max_input_length) is not int or not (1 <= max_input_length <= 131072):
        raise ConversionError(
            "INVALID_INPUT", "max_input_length must be an integer from 1 to 131072."
        )
    if len(markdown) > max_input_length:
        raise ConversionError(
            "LIMIT",
            f"Input contains at least {len(markdown)} UTF-16 units; maximum is {max_input_length}.",
        )
    try:
        size = len(markdown.encode("utf-16-le")) // 2
    except UnicodeEncodeError:
        raise ConversionError("INVALID_INPUT") from None
    if size > max_input_length:
        raise ConversionError(
            "LIMIT",
            f"Input contains {size} UTF-16 units; maximum is {max_input_length}.",
        )
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", markdown):
        raise ConversionError("INVALID_INPUT")
    return size


def _parse(
    markdown: str, ai_draft: bool = False, table_layout: bool = False
) -> SyntaxTreeNode:
    parser = MarkdownIt(
        "commonmark",
        {"html": True, "maxNesting": 100, "strikethrough_single_tilde": True},
    ).enable(["table", "strikethrough"])
    parser.use(footnote_plugin, inline=False)
    if ai_draft or table_layout:
        parser.block.ruler.at(
            "table", _draft.table_rule, {"alt": ["paragraph", "reference"]}
        )
    if ai_draft:
        # Before "escape", so \( and \[ reach the rule with their backslashes.
        # Code spans, autolinks and raw HTML start at other characters and
        # are consumed by their own rules first.
        parser.inline.ruler.before("escape", "draft_math", _draft.math_rule)

    def keep_unreferenced(state):
        # The upstream tail rule only emits definitions registered in this list.
        notes = state.env.get("footnotes", {})
        entries = notes.get("list", {})
        for label, index in notes.get("refs", {}).items():
            if index == -1:
                entries[len(entries)] = {"label": label[1:], "count": 0}

    parser.core.ruler.before(
        "footnote_tail", "preserve_source_notes", keep_unreferenced
    )
    # Parse destinations into tokens. The renderer alone decides which become links.
    parser.normalizeLink = lambda url: url
    parser.normalizeLinkText = lambda url: url
    parser.validateLink = lambda _: True
    return SyntaxTreeNode(parser.parse(markdown))


_CELL_STYLE = "border:1px solid #d0d7de;padding:6px 10px;text-align:"
_ALIGNMENTS = {
    "text-align:left": "left",
    "text-align:center": "center",
    "text-align:right": "right",
}


class _Renderer:
    def __init__(
        self,
        target: Target,
        policy: Policy,
        size: int,
        ai_draft: bool = False,
        table_mode: TableMode = "auto",
        language: str = "en",
    ):
        self.language = language
        self.ai_draft = ai_draft
        self.table_mode = table_mode
        self.saw_table = False
        self.target = target
        self.mobile_chat = target in ("whatsapp", "google-chat")
        self.policy = policy
        self.rich = target in _RICH_TARGETS
        self.marker = {
            "whatsapp": "*",
            "threema": "*",
            "viber": "*",
            "google-chat": "*",
            "discord": "**",
            "telegram": "**",
        }.get(target)
        self.warnings: list[str] = []
        self.budget = min(262144, 1024 + 32 * size)
        self.nodes = 0
        self.work_units = 0

    def warn(self, code: str) -> None:
        if self.policy == "strict":
            raise ConversionError(
                "LOSS", f"Strict conversion would lose content: {code}."
            )
        if code not in self.warnings:
            self.warnings.append(code)

    def visit(self, n: SyntaxTreeNode, depth: int) -> Fragment:
        part = self.render_node(n, depth)
        self.work_units += len(part.text.encode("utf-16-le")) // 2 + part.html_units
        if self.work_units > 4194304:
            raise ConversionError("LIMIT", "Exceeded the intermediate work budget.")
        return part

    def render_table(self, n: SyntaxTreeNode, depth: int) -> Fragment:
        trs = [row for section in n.children for row in section.children]
        if len(trs) > 257 or any(len(row.children) > 32 for row in trs):
            raise ConversionError(
                "LIMIT", "Tables support up to 257 rows and 32 columns."
            )
        if original := n.meta.get("original_rows"):
            text = "\n".join(original)
            if self.marker and re.search(r"[*_~`]", text):
                self.warn("AMBIGUOUS_MARKER")
            nodes = []
            for i, line in enumerate(original):
                if i:
                    nodes.append(_Node("br"))
                nodes.extend(text_nodes(line))
            return Fragment(text, [_Node("p", nodes)])
        self.saw_table = True
        marker = self.marker
        if self.table_mode == "code":
            self.marker = None
        rows = [[self.visit(cell, depth + 3) for cell in row.children] for row in trs]
        self.marker = marker
        header = rows[0]
        enhanced = self.ai_draft or self.table_mode != "auto"
        label_rows = max(1, len(rows) - 1) if enhanced else len(rows) - 1
        if sum(len(c.text) for c in header) * label_rows > self.budget:
            raise ConversionError("LIMIT", "Table labels exceed the output budget.")
        if self.table_mode == "code":
            return self.render_table_code(rows)
        body_rows = rows[1:]
        if enhanced and not body_rows:
            # A header-only table becomes one labeled row of empty fields.
            body_rows = [[_literal("") for _ in header]]
        stacked = enhanced and not self.rich
        named_rows = (
            stacked
            and len(header) > 1
            and len(header[0].nodes) == 1
            and header[0].nodes[0].kind == "text"
            and all(c.isalpha() or c == " " for c in header[0].text)
        )
        cards = []
        card_nodes = []
        for row in body_rows:
            fields = []
            nodes: list[_Node] = []
            for i, (h, c) in enumerate(zip(header, row)):
                label = h.text or f"Column {i + 1}"
                if h.trailing_web_url:
                    label += " "
                empty = not c.text and (self.mobile_chat or enhanced)
                value = "—" if empty else c.text
                fields.append(f"{label}: {value}")
                if i:
                    nodes.append(_Node("br"))
                nodes.extend(text_nodes(label + ": "))
                nodes.extend(text_nodes("—") if empty else c.nodes)
            if named_rows and len(row[0].nodes) == 1:
                first = row[0].nodes[0]
                if (
                    first.kind == "strong"
                    and len(first.children) == 1
                    and first.children[0].kind == "text"
                    and any(c.isalpha() for c in first.children[0].text)
                ):
                    fields[0] = row[0].text
            cards.append(
                "- " + " · ".join(fields)
                if self.mobile_chat and not stacked
                else "\n".join(fields)
            )
            card_nodes.append(_Node("p", nodes))
        separator = "\n" if self.mobile_chat and not stacked else "\n\n"
        text = separator.join(cards) if cards else " | ".join(c.text for c in header)
        if self.table_mode == "cards" and self.rich:
            self.warn("TABLE_AS_ROWS")
            return Fragment(text, card_nodes)
        if not self.rich or self.target == "slack":
            self.warn("TABLE_AS_ROWS")
            parts = []
            for i, line in enumerate(text.split("\n")):
                if i:
                    parts.append(_Node("br"))
                parts.extend(text_nodes(line))
            return Fragment(text, [_Node("p", parts)])

        styled = self.ai_draft and self.target == "email"
        aligns = [
            _ALIGNMENTS.get(str(cell.attrs.get("style", "")), "left")
            for cell in trs[0].children
        ]

        def row_node(row: list[Fragment], tag: str) -> _Node:
            return _Node(
                "tr",
                [
                    _Node(
                        tag,
                        cell.nodes,
                        style=_CELL_STYLE + aligns[i] if styled else None,
                    )
                    for i, cell in enumerate(row)
                ],
            )

        return Fragment(
            text,
            [
                _Node(
                    "table",
                    [
                        _Node("thead", [row_node(header, "th")]),
                        _Node("tbody", [row_node(row, "td") for row in rows[1:]]),
                    ],
                    style="border-collapse:collapse" if styled else None,
                )
            ],
        )

    def render_table_code(self, rows: list[list[Fragment]]) -> Fragment:
        self.warn("TABLE_AS_ROWS")
        text = "\n".join(
            " | ".join(
                cell.text.replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ")
                or "—"
                for cell in row
            )
            for row in rows
        )
        if self.rich:
            return Fragment(text, [_Node("pre", [_Node("code", text_nodes(text))])])
        return Fragment(self.fence_block(text), [_Node("p", text_nodes(text))])

    def fence_block(self, code: str) -> str:
        """Fence block code natively, or indent it when a fence cannot hold it."""
        if not self.marker or self.target == "threema":
            self.warn("FORMAT_AS_TEXT")
            return code
        if "```" not in code:
            return "```\n" + code + "\n```"
        self.warn("FORMAT_AS_TEXT")
        return "\n".join("    " + line for line in code.split("\n"))

    def render_node(self, n: SyntaxTreeNode, depth: int) -> Fragment:
        self.nodes += 1
        if depth > 48 or self.nodes > 8192:
            raise ConversionError(
                "LIMIT", "Exceeded 48 levels of nesting or 8192 document nodes."
            )
        kind = n.type
        if kind == "table":
            return self.render_table(n, depth)
        if kind == "link" and n.markup == "autolink":
            # The autogenerated label is a literal address, including underscores.
            label = n.children[0].content
            return self.render_link(n, _literal(label))
        children, fragment = self.render_children(n, depth)
        text, content = fragment.text, fragment.nodes
        if kind == "footnote_ref":
            return _literal(f"[{n.meta['id'] + 1}]")
        if kind == "footnote_anchor":
            return _literal("")
        if kind == "footnote":
            label = f"[{n.meta['id'] + 1}] "
            if (
                self.ai_draft
                and self.target == "email"
                and content
                and content[0].kind == "p"
            ):
                content[0].children = text_nodes(label) + content[0].children
                return Fragment(label + text, [_Node("div", content)])
            return Fragment(label + text, [_Node("div", text_nodes(label) + content)])
        if kind == "footnote_block":
            return Fragment(text, content)
        if kind in ("root", "inline", "th", "td"):
            return fragment
        if kind == "math_inline":
            converted = (
                None
                if n.markup == "$" and re.fullmatch(r"[0-9.,]+", n.content)
                else _draft.convert_math(n.content)
            )
            value = n.meta["raw"] if converted is None else converted
            if self.marker and re.search(r"[*_~`]", value):
                self.warn("AMBIGUOUS_MARKER")
            return _literal(value)
        if kind == "text" and self.ai_draft:
            return self.render_draft_text(n.content.replace("\f", "�"))
        if kind in ("text", "html_block", "html_inline"):
            if kind != "text":
                self.warn("RAW_HTML_LITERAL")
            elif self.marker and re.search(r"[*_~`]", n.content):
                self.warn("AMBIGUOUS_MARKER")
            return _literal(
                n.content.rstrip("\n")
                if kind == "html_block"
                else n.content.replace("\f", "�")
            )
        if kind in ("softbreak", "hardbreak"):
            return Fragment(
                "\n", [_Node("br")] if kind == "hardbreak" else text_nodes("\n")
            )
        if kind == "hr":
            return Fragment("—", [_Node("hr")])
        if kind in ("code_inline", "code_block", "fence"):
            return self.render_code(n)
        if kind in ("image", "link"):
            return self.render_link(n, fragment)
        if kind in ("ordered_list", "bullet_list"):
            return self.render_list(n, children, content)
        if kind == "list_item":
            return self.render_item(n, children, content)
        if kind == "paragraph" and n.hidden:
            return Fragment(text, content)
        return self.render_styled(n, fragment)

    def render_draft_text(self, value: str) -> Fragment:
        """Rewrite prose only: citations and bare HTTP URLs. Never code or HTML."""
        value = _draft.replace_citations(value)
        pieces: list[str] = []
        nodes: list[_Node] = []
        last = 0
        for start, end, url in _draft.bare_urls(value):
            if _normalize_link(url) is None:
                continue
            clean = _draft.strip_tracking(url)
            href = _normalize_link(clean)
            if href is None:
                clean, href = url, _normalize_link(url)
            prefix = value[last:start]
            pieces += [prefix, clean]
            if self.target == "email":
                nodes += text_nodes(prefix) + [_Node("a", text_nodes(clean), url=href)]
            last = end
        pieces.append(value[last:])
        text = "".join(pieces)
        if self.target == "email":
            nodes += text_nodes(value[last:])
        else:
            nodes = text_nodes(text)
        if self.marker and re.search(r"[*_~`]", text):
            self.warn("AMBIGUOUS_MARKER")
        return Fragment(text, nodes)

    def apply_callout(self, n: SyntaxTreeNode, text: str, content: list[_Node]):
        """Turn a leading GitHub [!NOTE] marker of a quote into "Note: …"."""
        first = n.children[0] if n.children else None
        if not (
            first
            and first.type == "paragraph"
            and first.children
            and first.children[0].children
            and first.children[0].children[0].type == "text"
            and _draft.callout(first.children[0].children[0].content)
        ):
            return text, content
        match = _draft.callout(text)
        if not match:
            return text, content
        label = match[1].capitalize() + ":"
        if label == "Tip:" and self.language == "de":
            label = "Tipp:"

        def relabel(rest: str) -> str:
            if rest.startswith("\n") and not rest.startswith("\n\n"):
                rest = rest[1:]
            return label + (" " + rest if rest and rest[0] != "\n" else rest)

        text = relabel(text[match.end() :])
        para = content[0] if content and content[0].kind == "p" else None
        if para and para.children and para.children[0].kind == "text":
            head = para.children[0]
            node_match = _draft.callout(head.text or "")
            if node_match:
                rest = (head.text or "")[node_match.end() :]
                siblings = para.children[1:]
                # Drop the softbreak after a marker on its own line.
                if not rest and siblings and siblings[0].text == "\n":
                    siblings = siblings[1:]
                if rest:
                    head.text = label + " " + rest
                else:
                    head.text = label + (" " if siblings else "")
                para.children = [head, *siblings]
        return text, content

    def render_styled(self, n: SyntaxTreeNode, fragment: Fragment) -> Fragment:
        text, content = fragment.text, fragment.nodes
        kind = n.type
        if kind == "blockquote" and self.ai_draft:
            text, content = self.apply_callout(n, text, content)
        tag = {
            "heading": n.tag,
            "paragraph": "p",
            "blockquote": "blockquote",
            "s": "del",
            "em": "em",
            "strong": "strong",
        }.get(kind)
        if tag:
            if not self.rich and (
                kind == "heading" or not self.marker and kind in ("s", "em", "strong")
            ):
                self.warn("FORMAT_AS_TEXT")
            if not self.rich and kind == "blockquote":
                native_quote = self.target in (
                    "whatsapp",
                    "google-chat",
                    "discord",
                    "telegram",
                )
                if not native_quote:
                    self.warn("FORMAT_AS_TEXT")
                if self.ai_draft or native_quote:
                    # Nested quotes accumulate one "> " per level.
                    text = "\n".join("> " + line for line in text.split("\n"))
            if self.marker:
                punctuation = {
                    "strong": self.marker,
                    "heading": self.marker,
                    "em": "__" if self.target == "telegram" else "_",
                    "s": "~~" if self.target in ("telegram", "discord") else "~",
                }.get(kind, "")
                inline_kinds = (
                    [
                        child.type
                        for child in n.children[0].children
                        if child.type != "text" or child.content
                    ]
                    if kind == "heading" and n.children
                    else []
                )
                # Wrapping a heading around bold text would nest identical
                # markers ("**Bold* rest*"); drafts keep the inner bold only.
                nested_bold = inline_kinds == ["strong"] or (
                    self.ai_draft
                    and kind == "heading"
                    and any(child.type == "strong" for child in n.walk())
                )
                if punctuation and not nested_bold:
                    text = _style_text(text, punctuation, fragment.trailing_web_url)
            return Fragment(
                text,
                [_Node(tag, content)],
                fragment.trailing_web_url,
                fragment.starts_with_web_url and text == fragment.text,
            )
        self.warn("UNSUPPORTED_LITERAL")
        return Fragment(text or n.content, content or text_nodes(n.content))

    def render_code(self, n: SyntaxTreeNode) -> Fragment:
        kind = n.type
        code = n.content if kind == "code_inline" else n.content.removesuffix("\n")
        body = _Node("code", text_nodes(code))
        rendered = code
        if not self.rich and self.ai_draft:
            rendered = self.draft_code(code, inline=kind == "code_inline")
        elif not self.rich:
            if self.marker and self.target != "threema" and "`" not in code:
                fence = (
                    "```" if kind != "code_inline" or self.target == "viber" else "`"
                )
                rendered = fence + code + fence
            else:
                self.warn("FORMAT_AS_TEXT")
        return Fragment(
            rendered, [body] if kind == "code_inline" else [_Node("pre", [body])]
        )

    def draft_code(self, code: str, *, inline: bool) -> str:
        """Choose the native chat fence that can hold the literal code unchanged."""
        if not self.marker or self.target == "threema":
            self.warn("FORMAT_AS_TEXT")
            return code
        if not inline:
            return self.fence_block(code)
        if "`" not in code:
            return (
                ("```" if self.target == "viber" else "`")
                + code
                + ("```" if self.target == "viber" else "`")
            )
        if "```" not in code and not code.startswith("`") and not code.endswith("`"):
            return "```" + code + "```"
        self.warn("FORMAT_AS_TEXT")
        return code

    def render_link(self, n: SyntaxTreeNode, fragment: Fragment) -> Fragment:
        text, content = fragment.text, fragment.nodes
        kind = n.type
        if _has_link(content):
            content = text_nodes(text)
        url = str(n.attrs.get("src" if kind == "image" else "href", ""))
        if kind == "image":
            self.warn("IMAGE_AS_LINK")
        normalized = _normalize_link(url)
        if normalized is None:
            self.warn("LINK_OMITTED")
            return Fragment(
                text, content, fragment.trailing_web_url, fragment.starts_with_web_url
            )
        authored = (url, normalized)
        if self.ai_draft:
            stripped = _draft.strip_tracking(url)
            stripped_normalized = _normalize_link(stripped)
            if stripped_normalized is not None:
                authored += (stripped, stripped_normalized)
                url, normalized = stripped, stripped_normalized
        display = _display_link(url, normalized)
        if not text or text in authored:
            text, content = display, text_nodes(display)
        web = self.mobile_chat and normalized.lower().startswith(("http:", "https:"))
        if web and len(content) == 1 and content[0].kind == "text":
            host = re.split(r"[:/?#]", display.split("://", 1)[1], maxsplit=1)[0]
            if host.translate(_ASCII_LOWER) == text.translate(_ASCII_LOWER):
                text = display
        parenthesized = False
        if text != display:
            if web:
                text += (" : " if fragment.trailing_web_url else ": ") + display
            else:
                text = f"{text} ({display})"
                parenthesized = not self.rich
        return Fragment(
            text,
            [_Node("a", content, url=normalized)],
            display if web else "",
            web and (text == display or fragment.starts_with_web_url),
            parenthesized,
        )

    def render_list(
        self, n: SyntaxTreeNode, children: list[Fragment], content: list[_Node]
    ) -> Fragment:
        kind = n.type
        ordered = kind == "ordered_list"
        start = int(n.attrs.get("start", 1))

        def number(i: int) -> int:
            # Drafts keep authored numbers such as "1." followed by "10.".
            info = n.children[i].info if i < len(n.children) else ""
            if self.ai_draft and info.isascii() and info.isdigit():
                return int(info)
            return start + i

        lines = []
        for i, child in enumerate(children):
            prefix = f"{number(i)}. " if ordered else "- "
            if not ordered and self.ai_draft and not self.rich and child.rendered_task:
                prefix = ""
            lines.append(prefix + child.text.replace("\n", "\n  "))
        tag = "ol" if ordered else "ul"
        return Fragment(
            "\n".join(lines), [_Node(tag, content, start=start if ordered else None)]
        )

    @staticmethod
    def render_item(
        n: SyntaxTreeNode, children: list[Fragment], content: list[_Node]
    ) -> Fragment:
        text = "".join(
            (("\n\n" if child.type == "paragraph" else "\n") if i else "") + part.text
            for i, (child, part) in enumerate(zip(n.children, children))
        )
        rendered_task = False
        if n.children and n.children[0].type == "paragraph":
            inline = n.children[0].children[0]
            task = re.match(r"^\[([ xX])\][ \t]+", inline.content)
            if task:
                mark = "☐ " if task[1] == " " else "☑ "
                first = (
                    content[0].children
                    if content and content[0].kind == "p"
                    else content
                )
                if (
                    first
                    and first[0].kind == "text"
                    and first[0].text.startswith(task[0])
                ):
                    first[0].text = mark + first[0].text[task.end() :]
                    text = mark + text[task.end() :]
                    rendered_task = True
        return Fragment(text, [_Node("li", content)], rendered_task=rendered_task)

    @staticmethod
    def flatten_link_parentheses(
        nodes: list[SyntaxTreeNode], children: list[Fragment]
    ) -> None:
        """Render "([label](url))" as "label (url)", not "(label (url))".

        Only parentheses that enclose nothing but the link are redundant;
        any other grouping such as "(see [label](url))" is kept.
        """
        for i in range(1, len(children) - 1):
            before, link, after = children[i - 1], children[i], children[i + 1]
            if (
                link.parenthesized_link
                and nodes[i].type == "link"
                and nodes[i - 1].type == nodes[i + 1].type == "text"
                and re.search(r"(?:^|\s)\($", before.text)
                and after.text.startswith(")")
            ):
                children[i - 1] = _literal(before.text[:-1])
                children[i + 1] = _literal(after.text[1:])

    def render_children(self, n: SyntaxTreeNode, depth: int):
        kind = n.type
        nodes_in_block = n.children
        if kind == "footnote":
            # After a list or quote, the parser appends backlinks as block siblings.
            nodes_in_block = [c for c in nodes_in_block if c.type != "footnote_anchor"]
        children = []
        for i, child in enumerate(nodes_in_block):
            if (self.ai_draft or self.target == "whatsapp") and _numeric_emphasis(
                nodes_in_block, i
            ):
                if self.ai_draft and self.marker and self.target != "whatsapp":
                    self.warn("AMBIGUOUS_MARKER")
                elif not self.ai_draft:
                    self.visit(child, depth + 1)
                children.append(_literal("*" + child.children[0].content + "*"))
            else:
                children.append(self.visit(child, depth + 1))
        if self.ai_draft and kind == "inline":
            self.flatten_link_parentheses(nodes_in_block, children)

        sep = (
            ("\n" if self.policy == "compact" else "\n\n")
            if kind in ("root", "blockquote", "footnote", "footnote_block")
            else ""
        )
        if self.mobile_chat:
            text, trailing_web_url, starts_with_web_url = _join_fragments(children, sep)
        else:
            text = sep.join(part.text for part in children)
            trailing_web_url, starts_with_web_url = "", False
        content = []
        for i, child in enumerate(nodes_in_block):
            child_nodes = children[i].nodes
            if child.type == "html_block" and (
                (i and nodes_in_block[i - 1].type == "html_block")
                or (
                    i + 1 < len(nodes_in_block)
                    and nodes_in_block[i + 1].type == "html_block"
                )
            ):
                child_nodes = [_Node("p", child_nodes)]
            content.extend(child_nodes)
        return children, Fragment(text, content, trailing_web_url, starts_with_web_url)


def _render(
    markdown: str,
    target: Target,
    *,
    policy: Policy,
    max_input_length: int,
    ai_draft: bool = False,
    table_mode: TableMode = "auto",
    language: str = "en",
) -> tuple[Fragment, list[str], bool]:
    size = _validate(markdown, target, policy, max_input_length)
    _validate_options(ai_draft, table_mode)
    if not isinstance(language, str):
        raise ConversionError("INVALID_INPUT", "Expected a message language tag.")
    primary_language = language.lower().replace("_", "-").split("-", 1)[0]
    renderer = _Renderer(target, policy, size, ai_draft, table_mode, primary_language)
    try:
        result = renderer.visit(
            _parse(markdown.removeprefix("\ufeff"), ai_draft, table_mode != "auto"), 0
        )
    except RecursionError:
        raise ConversionError("LIMIT", "Markdown exceeds the nesting limit.") from None
    if (
        max(len(result.text.encode("utf-16-le")) // 2, result.html_units)
        > renderer.budget
    ):
        raise ConversionError(
            "LIMIT", f"Output exceeds {renderer.budget} UTF-16 units."
        )
    return result, sorted(renderer.warnings), renderer.saw_table


def convert(
    markdown: str,
    target: Target = "plaintext",
    *,
    policy: Policy = "readable",
    max_input_length: int = 32768,
    ai_draft: bool = False,
    table_mode: TableMode = "auto",
    language: str = "en",
) -> Result:
    """Render one complete draft. Length bounds count UTF-16 code units.

    ai_draft opts into AI draft cleanup: math, citations, tracking parameters,
    native chat fences and draft-friendly quotes, lists and tables.
    table_mode "cards" forces labeled rows and "code" a pipe-separated code
    block; "auto" keeps each target's native table rendering. Opting into
    either returns a DraftResult with has_table. The optional language tag
    selects the German [!TIP] label for German drafts; English is the default.
    """
    value, warnings, saw_table = _render(
        markdown,
        target,
        policy=policy,
        max_input_length=max_input_length,
        ai_draft=ai_draft,
        table_mode=table_mode,
        language=language,
    )
    fields = (
        target,
        value.text,
        value.html if target in _RICH_TARGETS else None,
        _diagnostics(warnings),
    )
    if ai_draft or table_mode != "auto":
        return DraftResult(*fields, has_table=saw_table)
    return Result(*fields)


def _parse_document(
    markdown: str, *, policy: Policy = "readable", max_input_length: int = 32768
) -> _Document:
    """Project a Markdown syntax tree directly onto the versioned semantic document."""
    value, warnings, _ = _render(
        markdown, "html", policy=policy, max_input_length=max_input_length
    )
    return _Document(_Node("document", normalize_nodes(value.nodes)), tuple(warnings))
