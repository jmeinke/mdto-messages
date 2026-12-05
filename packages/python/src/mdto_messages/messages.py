"""Versioned document projection and offline message payloads."""

import json
import re
from itertools import pairwise
from typing import Literal, get_args, overload

from ._document import _Node
from .core import (
    ConversionError,
    _diagnostics,
    _normalize_link,
    _parse_document,
    _unknown_target,
    convert,
)
from .types import (
    Batch,
    DiscordBody,
    GoogleChatBody,
    MessageTarget,
    Policy,
    SlackBody,
    TeamsBody,
    TelegramBody,
    ThreemaBody,
    ViberBody,
    WhatsAppBody,
)


def _units(value: str) -> int:
    return len(value.encode("utf-16-le")) // 2


def _flatten(root: _Node):
    parts, spans, kinds = [], [], set()
    length = 0

    def add(value):
        nonlocal length
        length += _units(value)
        if length > 262144:
            raise ConversionError("LIMIT", "Document text exceeds 262144 UTF-16 units.")
        parts.append(value)

    def visit(n, pre=False):
        start = length
        k = n.kind
        kinds.add(k)
        if k == "text":
            add(n.text)
            return
        if k in ("br", "hr"):
            add("\n" if k == "br" else "—")
            return
        if k == "table":
            rows = [row for section in n.children for row in section.children]
            labels = [_flatten(cell)[0] for cell in rows[0].children] if rows else []
            if len(rows) == 1:
                add(" | ".join(labels))
            for i, row in enumerate(rows[1:]):
                if i:
                    add("\n\n")
                for j, cell in enumerate(row.children):
                    if j:
                        add("\n")
                    add((labels[j] or f"Column {j + 1}") + ": ")
                    visit(cell)
            return
        for i, c in enumerate(n.children):
            if k == "li" and c.kind in ("ol", "ul"):
                kinds.add("nested_list")
            if k in ("ol", "ul"):
                if i:
                    add("\n")
                add(f"{n.start + i}. " if k == "ol" else "- ")
            elif (i and k in ("document", "blockquote")) or (k == "div" and i > 1):
                add("\n\n")
            elif (
                i
                and k == "li"
                and c.kind in ("ul", "ol", "p", "pre", "blockquote", "table", "hr")
            ):
                add("\n")
            visit(c, pre or k == "pre")
        style = {
            "strong": "bold",
            "em": "italic",
            "del": "strikethrough",
            "pre": "pre",
            "code": "code",
            "a": "text_link",
        }.get(k)
        if k in ("h1", "h2", "h3", "h4", "h5", "h6"):
            style = "bold"
        if style and not pre and length > start:
            entity = {"type": style, "offset": start, "length": length - start}
            if n.url:
                entity["url"] = n.url
            spans.append(entity)

    visit(root)
    spans.sort(key=lambda s: (s["offset"], -s["length"]))
    unique = {tuple(span.items()): span for span in spans}
    return "".join(parts), list(unique.values()), kinds


def _chunks(text, limit, first_limit=None):
    start = offset = 0
    while start < len(text):
        budget = first_limit if start == 0 and first_limit is not None else limit
        if budget < _units(text[start]):
            budget = limit
        end = start
        size = 0
        preferred = None
        while end < len(text) and size + _units(text[end]) <= budget:
            if text[end] == "\n" and 2 * size >= budget:
                preferred = end + 1
            size += _units(text[end])
            end += 1
        if end < len(text) and preferred is not None:
            end = preferred
        chunk = text[start:end]
        yield offset, chunk
        offset += _units(chunk)
        start = end


def _blank(text: str) -> bool:
    return re.fullmatch(r"[\s\ufeff]*", text) is not None


def _discord_segments(text: str, *, canonical_only: bool = False):
    """Separate validated destinations from literal Markdown or surrounding prose."""
    start = 0
    for match in re.finditer(r"https?://[^\s\ufeff<>]+", text, re.IGNORECASE):
        url = match[0]
        extra = max(0, url.count(")") - url.count("("))
        trim = min(extra, len(url) - len(url.rstrip(")")))
        if trim:
            url = url[:-trim]
        normalized = _normalize_link(url)
        if normalized is not None and (not canonical_only or normalized == url):
            yield False, text[start : match.start()]
            yield True, normalized
            start = match.end() - trim
    yield False, text[start:]


def _discord_text(chunk: str) -> str:
    parts = []
    for is_url, text in _discord_segments(chunk, canonical_only=True):
        if not is_url:
            text = re.sub(r"([\\`*_~|<>#\[\]()\-+.])", r"\\\1", text)
        elif re.search(r"__|[`*~|\[\]]", text):
            text = f"<{text}>"
        parts.append(text)
    return "".join(parts)


def _slack_elements(chunk, start, spans):
    data = chunk.encode("utf-16-le")
    end = start + len(data) // 2
    spans_here = [
        e for e in spans if e["offset"] < end and e["offset"] + e["length"] > start
    ]
    points = {start, end}
    for e in spans_here:
        points.update((max(start, e["offset"]), min(end, e["offset"] + e["length"])))
    edges = sorted(points)
    elements = []
    for left, right in pairwise(edges):
        element = {
            "type": "text",
            "text": data[(left - start) * 2 : (right - start) * 2].decode("utf-16-le"),
        }
        styles = {}
        for e in spans_here:
            if e["offset"] <= left < e["offset"] + e["length"]:
                if e["type"] == "text_link":
                    element.update(type="link", url=e["url"])
                else:
                    styles[
                        {"strikethrough": "strike", "pre": "code"}.get(
                            e["type"], e["type"]
                        )
                    ] = True
        if styles:
            element["style"] = styles
        elements.append(element)
    return elements


def _slack_fallback(text: str) -> str:
    """Keep the escaped preview within Slack's budget, with room for a part number."""
    escapes = {"&": "&amp;", "<": "&lt;", ">": "&gt;"}
    parts = []
    units = 0
    for char in text:
        token = escapes.get(char, char)
        # Escapes are ASCII; supplementary-plane literals use two UTF-16 units.
        units += len(token) + (ord(char) > 0xFFFF)
        if units > 3900:
            parts.append("…")
            break
        parts.append(token)
    return "".join(parts)


def _slack_body(text, elements):
    return {
        "text": _slack_fallback(text),
        "mrkdwn": False,
        "blocks": [{"type": "rich_text", "elements": elements}],
    }


def _slack_section(node, kind="rich_text_section"):
    text, spans, _ = _flatten(node)
    return {"type": kind, "elements": _slack_elements(text, 0, spans)}


def _slack_list(node, indent=0):
    blocks = []
    group = None
    for index, item in enumerate(node.children):
        if item.kind != "li" or indent > 8:
            return None
        content = []
        nested = []
        for child in item.children:
            if child.kind in ("ul", "ol"):
                nested.append(child)
            elif nested or child.kind not in (
                "text",
                "strong",
                "em",
                "a",
                "code",
                "del",
                "br",
                "p",
            ):
                return None
            else:
                content.append(child)
        section = _slack_section(_Node("li", content))
        if not section["elements"]:
            return None
        if group is None:
            group = {
                "type": "rich_text_list",
                "style": "ordered" if node.kind == "ol" else "bullet",
                "elements": [],
            }
            if indent:
                group["indent"] = indent
            if node.kind == "ol":
                offset = node.start + index - 1
                if offset < 0:
                    return None
                if offset:
                    group["offset"] = offset
            blocks.append(group)
        group["elements"].append(section)
        for child in nested:
            children = _slack_list(child, indent + 1)
            if children is None:
                return None
            blocks.extend(children)
            group = None
    return blocks


_SLACK_LIMIT = 3000


def _list_slice(node: _Node, start: int, end: int) -> _Node:
    return _Node(
        node.kind,
        node.children[start:end],
        start=(node.start + start if node.kind == "ol" else None),
    )


def _slack_parts(node: _Node, run, warnings: list[str], room: int):
    text, spans, kinds = run
    size = _units(text)
    if not size:
        if kinds.intersection({"ol", "ul", "blockquote", "pre"}):
            warnings.append("FORMAT_AS_TEXT")
        return
    kind = "rich_text_section"
    if node.kind in ("ul", "ol"):
        native = _slack_list(node) if size <= _SLACK_LIMIT else None
        if native is not None:
            yield text, native
            return
        warnings.append("FORMAT_AS_TEXT")
    elif node.kind == "blockquote" and all(c.kind == "p" for c in node.children):
        kind = "rich_text_quote"
    elif node.kind == "pre":
        kind = "rich_text_preformatted"
        spans = []
    elif node.kind == "hr" or kinds.intersection({"ul", "ol", "blockquote", "pre"}):
        warnings.append("FORMAT_AS_TEXT")
    chunks = ((0, text),) if size <= _SLACK_LIMIT else _chunks(text, _SLACK_LIMIT, room)
    for offset, chunk in chunks:
        yield (
            chunk,
            [{"type": kind, "elements": _slack_elements(chunk, offset, spans)}],
        )


def _slack_messages(root: _Node, warnings: list[str]):
    bodies, pending, summaries = [], [], []
    size = 0

    def room():
        return _SLACK_LIMIT - size - (2 if pending else 0)

    def flush():
        nonlocal size, pending, summaries
        if pending:
            bodies.append(_slack_body("\n\n".join(summaries), pending))
            size, pending, summaries = 0, [], []

    def add_node(node, run):
        nonlocal size
        for index, (text, elements) in enumerate(
            _slack_parts(node, run, warnings, room())
        ):
            units = _units(text)
            if index or units > room():
                flush()
            size += units + (2 if pending else 0)
            summaries.append(text)
            pending.extend(elements)

    for block in root.children:
        run = _flatten(block)
        if block.kind not in ("ul", "ol") or _units(run[0]) <= _SLACK_LIMIT:
            add_node(block, run)
            continue

        # Keep whole list items together when possible and preserve ordered offsets.
        first = used = 0
        for i in range(len(block.children)):
            item = _list_slice(block, i, i + 1)
            item_run = _flatten(item)
            units = _units(item_run[0])
            if i > first and used + 1 + units > room():
                group = _list_slice(block, first, i)
                add_node(group, _flatten(group))
                first, used = i, 0
            if units > _SLACK_LIMIT:
                add_node(item, item_run)
                first, used = i + 1, 0
            else:
                if i == first and units > room():
                    flush()
                used += units + (1 if i > first else 0)
        if first < len(block.children):
            group = _list_slice(block, first, len(block.children))
            add_node(group, _flatten(group))
    flush()
    if len(bodies) > 1:
        for i, body in enumerate(bodies, 1):
            body["text"] += f" ({i}/{len(bodies)})"
    return bodies


@overload
def to_messages(
    markdown: str,
    target: Literal["slack"],
    *,
    policy: Policy = "readable",
    max_input_length: int = 32768,
) -> Batch[SlackBody]: ...


@overload
def to_messages(
    markdown: str,
    target: Literal["telegram"],
    *,
    policy: Policy = "readable",
    max_input_length: int = 32768,
) -> Batch[TelegramBody]: ...


@overload
def to_messages(
    markdown: str,
    target: Literal["discord"],
    *,
    policy: Policy = "readable",
    max_input_length: int = 32768,
) -> Batch[DiscordBody]: ...


@overload
def to_messages(
    markdown: str,
    target: Literal["whatsapp"],
    *,
    policy: Policy = "readable",
    max_input_length: int = 32768,
) -> Batch[WhatsAppBody]: ...


@overload
def to_messages(
    markdown: str,
    target: Literal["threema"],
    *,
    policy: Policy = "readable",
    max_input_length: int = 32768,
) -> Batch[ThreemaBody]: ...


@overload
def to_messages(
    markdown: str,
    target: Literal["viber"],
    *,
    policy: Policy = "readable",
    max_input_length: int = 32768,
) -> Batch[ViberBody]: ...


@overload
def to_messages(
    markdown: str,
    target: Literal["teams"],
    *,
    policy: Policy = "readable",
    max_input_length: int = 32768,
) -> Batch[TeamsBody]: ...


@overload
def to_messages(
    markdown: str,
    target: Literal["google-chat"],
    *,
    policy: Policy = "readable",
    max_input_length: int = 32768,
) -> Batch[GoogleChatBody]: ...


def to_messages(
    markdown: str,
    target: MessageTarget,
    *,
    policy: Policy = "readable",
    max_input_length: int = 32768,
    ai_draft: bool = False,
    table_mode: str = "auto",
) -> Batch:
    """Build the provider request bodies in delivery order without sending them.

    Message bodies do not support the convert() opt-ins: a truthy ai_draft or a
    table_mode other than "auto" raises INVALID_INPUT instead of being ignored.
    """
    if ai_draft is not False or table_mode != "auto":
        raise ConversionError(
            "INVALID_INPUT",
            "to_messages does not support ai_draft or table_mode; use convert().",
        )
    strict = policy == "strict"
    if target not in get_args(MessageTarget):
        raise _unknown_target(target, get_args(MessageTarget))
    if target in ("whatsapp", "threema", "viber", "teams", "google-chat"):
        draft = convert(
            markdown, target, policy=policy, max_input_length=max_input_length
        )
        text = draft.text
        warnings = [d["code"] for d in draft.diagnostics]
        if _blank(text):
            if strict:
                raise ConversionError("LOSS")
            return Batch([], _diagnostics(warnings + ["EMPTY_MESSAGE"]))
        if target == "whatsapp":
            if _units(text) > 4096:
                raise ConversionError(
                    "LIMIT", "WhatsApp text exceeds 4096 UTF-16 units."
                )
            body = {
                "messaging_product": "whatsapp",
                "type": "text",
                "text": {"body": text, "preview_url": False},
            }
        elif target == "viber":
            if _units(text) > 7000:
                raise ConversionError("LIMIT", "Viber text exceeds 7000 UTF-16 units.")
            body = {"type": "text", "text": text}
        elif target == "threema":
            if len(text.encode()) > 3500:
                raise ConversionError("LIMIT", "Threema text exceeds 3500 UTF-8 bytes.")
            body = {"text": text}
        elif target == "teams":
            body = {"body": {"contentType": "html", "content": draft.html}}
        else:
            if "<" in text:
                if strict:
                    raise ConversionError("LOSS")
                warnings.append("MENTION_AS_TEXT")
                text = text.replace("<", "‹")
            body = {"text": text, "markupSyntax": "MARKUP_SYNTAX_CHAT"}
        if target in ("teams", "google-chat"):
            size = len(
                json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()
            )
            limit = 24000 if target == "teams" else 32000
            if size > limit:
                raise ConversionError(
                    "LIMIT", f"{target} request body exceeds the {limit}-byte budget."
                )
        return Batch([body], _diagnostics(warnings))
    doc = _parse_document(markdown, policy=policy, max_input_length=max_input_length)
    text, spans, kinds = _flatten(doc.root)
    warnings = list(doc.warnings)
    if "table" in kinds:
        warnings.append("TABLE_AS_ROWS")
    if target == "slack":
        messages = _slack_messages(doc.root, warnings)
        if _blank(text):
            messages = []
            warnings.append("EMPTY_MESSAGE")
        if warnings and strict:
            raise ConversionError("LOSS")
        return Batch(messages, _diagnostics(warnings))
    if kinds.intersection({"nested_list", "blockquote"}) or (
        target == "discord" and spans
    ):
        warnings.append("FORMAT_AS_TEXT")
    if target == "discord":
        text = convert(
            markdown,
            policy="compact" if policy == "compact" else "readable",
            max_input_length=max_input_length,
        ).text
        # IDNA can expand a short Unicode host beyond the provider's limit.
        # Measure and split the canonical representation before escaping it.
        text = "".join(segment for _, segment in _discord_segments(text))
        if _units(text) > 262144:
            raise ConversionError("LIMIT", "Discord text exceeds 262144 UTF-16 units.")
    if _blank(text):
        warnings.append("EMPTY_MESSAGE")
    if target == "telegram":

        def overlaps(left, right):
            return (
                left["offset"] < right["offset"] + right["length"]
                and right["offset"] < left["offset"] + left["length"]
            )

        links = [e for e in spans if e["type"] == "text_link"]
        codes = [
            e
            for e in spans
            if e["type"] in ("code", "pre")
            and not any(overlaps(e, link) for link in links)
        ]
        kept = [
            e
            for e in spans
            if (
                e in codes
                if e["type"] in ("code", "pre")
                else not any(overlaps(e, c) for c in codes)
            )
        ]
        if len(kept) != len(spans):
            warnings.append("ENTITY_SIMPLIFIED")
        spans = kept
    if warnings and strict:
        raise ConversionError("LOSS")
    messages = []
    if not _blank(text):
        for start, chunk in _chunks(text, {"telegram": 4096, "discord": 1000}[target]):
            if target == "telegram":
                entities = []
                for e in spans:
                    left = max(start, e["offset"])
                    right = min(start + _units(chunk), e["offset"] + e["length"])
                    if left < right:
                        entities.append(
                            {**e, "offset": left - start, "length": right - left}
                        )
                if len(entities) > 100 or _blank(chunk):
                    raise ConversionError(
                        "LIMIT",
                        "A Telegram chunk is blank or contains more than 100 entities.",
                    )
                messages.append({"text": chunk, "entities": entities})
            else:
                content = _discord_text(chunk)
                messages.append({"content": content, "allowed_mentions": {"parse": []}})
    return Batch(messages, _diagnostics(warnings))
