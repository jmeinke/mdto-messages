"""Versioned document projection and offline message payloads."""

import json
import re
from itertools import pairwise
from typing import Literal, get_args, overload

from .core import (
    ConversionError,
    _allowed,
    _diagnostics,
    _unknown_target,
    convert,
    parse_document,
)
from .document import Node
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


def _flatten(root: Node):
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


def _chunks(text, limit):
    start = offset = 0
    while start < len(text):
        end = start
        size = 0
        preferred = None
        while end < len(text) and size + _units(text[end]) <= limit:
            size += _units(text[end])
            if text[end] == "\n" and size > limit // 2:
                preferred = end + 1
            end += 1
        if end < len(text) and preferred is not None:
            end = preferred
        chunk = text[start:end]
        yield offset, chunk
        offset += _units(chunk)
        start = end


def _blank(text: str) -> bool:
    return re.fullmatch(r"[\s\ufeff]*", text) is not None


def _discord_text(chunk: str) -> str:
    def escape(text: str) -> str:
        return re.sub(r"([\\`*_~|<>#\[\]()\-+.])", r"\\\1", text)

    parts = []
    start = 0
    for match in re.finditer(r"https?://[^\s\ufeff<>]+", chunk, re.IGNORECASE):
        url = match[0]
        extra = max(0, url.count(")") - url.count("("))
        trim = min(extra, len(url) - len(url.rstrip(")")))
        if trim:
            url = url[:-trim]
        if _allowed(url):
            if re.search(r"__|[`*~|\[\]]", url):
                url = f"<{url}>"
            parts.extend((escape(chunk[start : match.start()]), url))
            start = match.end() - trim
    parts.append(escape(chunk[start:]))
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


def _slack_body(elements):
    return {"blocks": [{"type": "rich_text", "elements": elements}]}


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
        section = _slack_section(Node("li", content))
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


def _slack_native(root):
    elements = []
    pending = []
    for node in root.children:
        if node.kind in ("p", "h1", "h2", "h3", "h4", "h5", "h6"):
            pending.append(node)
            continue
        if pending:
            section = _slack_section(Node("document", pending))
            if section["elements"]:
                elements.append(section)
            pending = []
        if node.kind in ("ul", "ol"):
            blocks = _slack_list(node)
            if blocks is None:
                return None
            elements.extend(blocks)
        elif node.kind == "blockquote" and all(
            child.kind == "p" for child in node.children
        ):
            section = _slack_section(node, "rich_text_quote")
            if not section["elements"]:
                return None
            elements.append(section)
        elif node.kind == "pre":
            text, _, _ = _flatten(node)
            if not text:
                return None
            elements.append(
                {
                    "type": "rich_text_preformatted",
                    "elements": [{"type": "text", "text": text}],
                }
            )
        else:
            return None
    if pending:
        section = _slack_section(Node("document", pending))
        if section["elements"]:
            elements.append(section)
    return elements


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
) -> Batch:
    """Build the provider request bodies in delivery order without sending them."""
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
    doc = parse_document(markdown, policy=policy, max_input_length=max_input_length)
    text, spans, kinds = _flatten(doc.root)
    warnings = list(doc.warnings)
    if "table" in kinds:
        warnings.append("TABLE_AS_ROWS")
    structured_slack = target == "slack" and bool(
        kinds.intersection({"ul", "ol", "blockquote", "pre"})
    )
    if structured_slack and not _blank(text) and _units(text) <= 3000:
        elements = _slack_native(doc.root)
        if elements:
            if warnings and strict:
                raise ConversionError("LOSS")
            return Batch([_slack_body(elements)], _diagnostics(warnings))
    if (
        structured_slack
        or kinds.intersection({"nested_list", "blockquote"})
        or (target == "discord" and spans)
    ):
        warnings.append("FORMAT_AS_TEXT")
    if target == "discord":
        text = convert(
            markdown,
            policy="compact" if policy == "compact" else "readable",
            max_input_length=max_input_length,
        ).text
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
        for start, chunk in _chunks(
            text, {"telegram": 4096, "slack": 3000, "discord": 1000}[target]
        ):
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
            elif target == "slack":
                elements = _slack_elements(chunk, start, spans)
                messages.append(
                    _slack_body([{"type": "rich_text_section", "elements": elements}])
                )
            else:
                content = _discord_text(chunk)
                messages.append({"content": content, "allowed_mentions": {"parse": []}})
    return Batch(messages, _diagnostics(warnings))
