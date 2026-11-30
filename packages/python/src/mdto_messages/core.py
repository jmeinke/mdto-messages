"""Offline Markdown conversion. All mutable state belongs to a single call."""

import re
import unicodedata
from dataclasses import dataclass
from typing import Literal, cast, get_args

import idna
from markdown_it import MarkdownIt
from markdown_it.tree import SyntaxTreeNode
from mdit_py_plugins.footnote import footnote_plugin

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


@dataclass(frozen=True)
class Fragment:
    text: str
    nodes: list[_Node]
    # Terminal URL, including any following sentence punctuation.
    trailing_web_url: str = ""
    starts_with_web_url: bool = False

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


def _parse(markdown: str) -> SyntaxTreeNode:
    parser = MarkdownIt(
        "commonmark",
        {"html": True, "maxNesting": 100, "strikethrough_single_tilde": True},
    ).enable(["table", "strikethrough"])
    parser.use(footnote_plugin, inline=False)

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


class _Renderer:
    def __init__(self, target: Target, policy: Policy, size: int):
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
        rows = [[self.visit(cell, depth + 3) for cell in row.children] for row in trs]
        header = rows[0]
        if sum(len(c.text) for c in header) * (len(rows) - 1) > self.budget:
            raise ConversionError("LIMIT", "Table labels exceed the output budget.")
        cards = []
        for row in rows[1:]:
            fields = []
            for i, (h, c) in enumerate(zip(header, row)):
                label = h.text or f"Column {i + 1}"
                if h.trailing_web_url:
                    label += " "
                value = "—" if self.mobile_chat and not c.text else c.text
                fields.append(f"{label}: {value}")
            cards.append(
                "- " + " · ".join(fields) if self.mobile_chat else "\n".join(fields)
            )
        separator = "\n" if self.mobile_chat else "\n\n"
        text = separator.join(cards) if cards else " | ".join(c.text for c in header)
        if not self.rich or self.target == "slack":
            self.warn("TABLE_AS_ROWS")
            parts = []
            for i, line in enumerate(text.split("\n")):
                if i:
                    parts.append(_Node("br"))
                parts.extend(text_nodes(line))
            return Fragment(text, [_Node("p", parts)])

        def row_node(row: list[Fragment], tag: str) -> _Node:
            return _Node("tr", [_Node(tag, cell.nodes) for cell in row])

        return Fragment(
            text,
            [
                _Node(
                    "table",
                    [
                        _Node("thead", [row_node(header, "th")]),
                        _Node("tbody", [row_node(row, "td") for row in rows[1:]]),
                    ],
                )
            ],
        )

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
            return Fragment(label + text, [_Node("div", text_nodes(label) + content)])
        if kind == "footnote_block":
            return Fragment(text, content)
        if kind in ("root", "inline", "th", "td"):
            return fragment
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

    def render_styled(self, n: SyntaxTreeNode, fragment: Fragment) -> Fragment:
        text, content = fragment.text, fragment.nodes
        kind = n.type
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
                if self.target in ("whatsapp", "google-chat", "discord", "telegram"):
                    text = "\n".join("> " + line for line in text.split("\n"))
                else:
                    self.warn("FORMAT_AS_TEXT")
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
                if punctuation and inline_kinds != ["strong"]:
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
        if not self.rich:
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
        display = _display_link(url, normalized)
        if not text or text in (url, normalized):
            text, content = display, text_nodes(display)
        web = self.mobile_chat and normalized.lower().startswith(("http:", "https:"))
        if web and len(content) == 1 and content[0].kind == "text":
            host = re.split(r"[:/?#]", display.split("://", 1)[1], maxsplit=1)[0]
            if host.translate(_ASCII_LOWER) == text.translate(_ASCII_LOWER):
                text = display
        if text != display:
            if web:
                text += (" : " if fragment.trailing_web_url else ": ") + display
            else:
                text = f"{text} ({display})"
        return Fragment(
            text,
            [_Node("a", content, url=normalized)],
            display if web else "",
            web and (text == display or fragment.starts_with_web_url),
        )

    @staticmethod
    def render_list(
        n: SyntaxTreeNode, children: list[Fragment], content: list[_Node]
    ) -> Fragment:
        kind = n.type
        ordered = kind == "ordered_list"
        start = int(n.attrs.get("start", 1))
        lines = [
            (f"{start + i}. " if ordered else "- ") + c.text.replace("\n", "\n  ")
            for i, c in enumerate(children)
        ]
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
        return Fragment(text, [_Node("li", content)])

    def render_children(self, n: SyntaxTreeNode, depth: int):
        kind = n.type
        nodes_in_block = n.children
        if kind == "footnote":
            # After a list or quote, the parser appends backlinks as block siblings.
            nodes_in_block = [c for c in nodes_in_block if c.type != "footnote_anchor"]
        children = [self.visit(c, depth + 1) for c in nodes_in_block]
        if self.target == "whatsapp":
            for i, part in enumerate(children):
                if _numeric_emphasis(nodes_in_block, i):
                    children[i] = _literal(
                        "*" + nodes_in_block[i].children[0].content + "*"
                    )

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
    markdown: str, target: Target, *, policy: Policy, max_input_length: int
) -> tuple[Fragment, list[str]]:
    size = _validate(markdown, target, policy, max_input_length)
    renderer = _Renderer(target, policy, size)
    try:
        result = renderer.visit(_parse(markdown.removeprefix("\ufeff")), 0)
    except RecursionError:
        raise ConversionError("LIMIT", "Markdown exceeds the nesting limit.") from None
    if (
        max(len(result.text.encode("utf-16-le")) // 2, result.html_units)
        > renderer.budget
    ):
        raise ConversionError(
            "LIMIT", f"Output exceeds {renderer.budget} UTF-16 units."
        )
    return result, sorted(renderer.warnings)


def convert(
    markdown: str,
    target: Target = "plaintext",
    *,
    policy: Policy = "readable",
    max_input_length: int = 32768,
) -> Result:
    """Render one complete draft. Length bounds count UTF-16 code units."""
    value, warnings = _render(
        markdown, target, policy=policy, max_input_length=max_input_length
    )
    return Result(
        target,
        value.text,
        value.html if target in _RICH_TARGETS else None,
        _diagnostics(warnings),
    )


def _parse_document(
    markdown: str, *, policy: Policy = "readable", max_input_length: int = 32768
) -> _Document:
    """Project a Markdown syntax tree directly onto the versioned semantic document."""
    value, warnings = _render(
        markdown, "html", policy=policy, max_input_length=max_input_length
    )
    return _Document(_Node("document", normalize_nodes(value.nodes)), tuple(warnings))
