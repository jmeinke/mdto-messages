"""Semantic document nodes shared by the Markdown renderers."""

from dataclasses import dataclass, field
from html import escape


@dataclass
class _Node:
    kind: str
    children: list["_Node"] = field(default_factory=list)
    text: str | None = None
    url: str | None = None
    start: int | None = None
    # Only ever assigned from fixed constants in the renderer, never from input.
    style: str | None = None


@dataclass
class _Document:
    root: _Node
    warnings: tuple[str, ...]
    version: int = 1

    def to_dict(self) -> dict:
        def serialize(n: _Node) -> dict:
            obj = {"kind": n.kind, "children": [serialize(c) for c in n.children]}
            for key in ("text", "url", "start"):
                value = getattr(n, key)
                if value is not None:
                    obj[key] = value
            return obj

        return {
            "version": self.version,
            "root": serialize(self.root),
            "warnings": list(self.warnings),
        }


def text_nodes(value: str) -> list[_Node]:
    return [_Node("text", text=value)] if value else []


def _opening(n: _Node) -> str:
    if n.kind == "a":
        return f'<a href="{escape(n.url or "", quote=True)}">'
    if n.kind == "ol" and n.start != 1:
        return f'<ol start="{n.start}">'
    if n.style:
        return f'<{n.kind} style="{escape(n.style, quote=True)}">'
    return f"<{n.kind}>"


def html_units(nodes: list[_Node]) -> int:
    """Measure exactly the serialized UTF-16 size without generating HTML."""
    size = 0
    for node in nodes:
        if node.kind == "text":
            value = node.text or ""
            size += len(value.encode("utf-16-le")) // 2
            size += 4 * value.count("&") + 3 * (value.count("<") + value.count(">"))
        else:
            size += len(_opening(node).encode("utf-16-le")) // 2
            if node.kind not in ("hr", "br"):
                size += html_units(node.children) + len(node.kind) + 3
    return size


def serialize_html(nodes: list[_Node]) -> str:
    parts = []
    for node in nodes:
        if node.kind == "text":
            parts.append(escape(node.text or "", quote=False))
        else:
            parts.append(_opening(node))
            if node.kind not in ("hr", "br"):
                parts.append(serialize_html(node.children))
                parts.append(f"</{node.kind}>")
    return "".join(parts)


def normalize_nodes(nodes: list[_Node]) -> list[_Node]:
    """Join adjacent literals before normalizing CRLF across token boundaries."""
    result = []
    pending = []

    def flush():
        if pending:
            value = "".join(pending).replace("\r\n", "\n").replace("\r", "\n")
            result.append(_Node("text", text=value))
            pending.clear()

    for node in nodes:
        if node.kind == "text":
            pending.append(node.text or "")
        else:
            flush()
            node.children = normalize_nodes(node.children)
            result.append(node)
    flush()
    return result
