"""Opt-in AI draft helpers. Every rewrite is bounded and fails closed to the source."""

import re

from markdown_it.rules_block.state_block import StateBlock
from markdown_it.rules_block.table import escapedSplit, getLine, table
from markdown_it.rules_inline import StateInline

# Bounded scans keep repeated unmatched delimiters linear in the input length.
_MATH_SCAN = 1024
_URL_LOOKBEHIND = 2048
_MATH_MAX = 1024
_MATH_WORDS = frozenset(
    ["sin", "cos", "tan", "log", "ln", "exp", "lim", "max", "min", "mod"]
)

_SUPERSCRIPT = dict(zip("0123456789+-=()ni", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱ"))
_SUBSCRIPT = dict(
    zip("0123456789+-=()aehijklmnoprstuvx", "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ")
)
_COMMANDS = {
    "to": "→",
    "rightarrow": "→",
    "leftarrow": "←",
    "Rightarrow": "⇒",
    "leftrightarrow": "↔",
    "approx": "≈",
    "times": "×",
    "cdot": "·",
    "pm": "±",
    "mp": "∓",
    "le": "≤",
    "leq": "≤",
    "ge": "≥",
    "geq": "≥",
    "ne": "≠",
    "neq": "≠",
    "lfloor": "⌊",
    "rfloor": "⌋",
    "infty": "∞",
    "ldots": "…",
    "cdots": "⋯",
    "sum": "∑",
    "partial": "∂",
    "in": "∈",
    "alpha": "α",
    "beta": "β",
    "gamma": "γ",
    "delta": "δ",
    "epsilon": "ε",
    "theta": "θ",
    "lambda": "λ",
    "mu": "μ",
    "pi": "π",
    "sigma": "σ",
    "tau": "τ",
    "phi": "φ",
    "omega": "ω",
    "Delta": "Δ",
    "Sigma": "Σ",
    "Omega": "Ω",
}
_MAX_CANDIDATES = 8


def _find_closer(src: str, start: int, limit: int, closer: str) -> int:
    """Index of the closing delimiter before limit, skipping escaped dollars.

    A code span between the delimiters prevents pairing. At most
    _MAX_CANDIDATES occurrences are examined, so the cost per opener is bounded.
    """
    tick = src.find("`", start, limit)
    stop = limit if tick == -1 else tick
    i = start
    for _ in range(_MAX_CANDIDATES):
        j = src.find(closer, i, stop)
        if j == -1:
            return -1
        if closer[0] == "$" and src[j - 1] == "\\":
            i = j + 1
            continue
        return j
    return -1


def _inside_url(src: str, pos: int) -> bool:
    """True when pos continues a bare URL, such as https://example.org/$a$."""
    low = max(0, pos - _URL_LOOKBEHIND)
    word = max(low, *(src.rfind(c, low, pos) + 1 for c in " \t\n"))
    return (
        (low > 0 and word == low)
        or "://" in src[word:pos]
        or src.startswith("www.", word)
    )


def math_rule(state: StateInline, silent: bool) -> bool:
    """Recognize paired $…$, $$…$$, \\(…\\) and \\[…\\] spans in prose."""
    src, pos, end = state.src, state.pos, state.posMax
    ch = src[pos]
    if ch == "$":
        opener = "$$" if src.startswith("$$", pos) else "$"
        closer = opener
    elif ch == "\\" and pos + 1 < end and src[pos + 1] in "([":
        opener = src[pos : pos + 2]
        closer = "\\)" if opener == "\\(" else "\\]"
    else:
        return False
    inner_start = pos + len(opener)
    if inner_start >= end or _inside_url(src, pos):
        return False
    limit = min(end, inner_start + _MATH_SCAN)
    if opener == "$":
        # Pandoc's currency rule: "$5 and $10" never pairs.
        before = src[pos - 1] if pos else ""
        if src[inner_start].isspace() or before.isalnum() or before == "$":
            return False
    close = _find_closer(src, inner_start, limit, closer)
    if close == -1 and limit < end:
        # Keep an oversized paired formula literal. Stop at a new opener,
        # code span or paragraph boundary so unmatched openers stay linear.
        boundary = re.compile(
            re.escape(closer) + "|" + re.escape(opener) + r"|`|\n\s*\n"
        )
        marker = boundary.search(src, inner_start, end)
        if marker and marker[0] == closer:
            close = marker.start()
    for _ in range(_MAX_CANDIDATES):
        if opener != "$" or close == -1:
            break
        if src[close - 1].isspace() or "\n" in src[inner_start:close]:
            return False
        after = src[close + 1] if close + 1 < end else ""
        if not after.isdigit() and after != "$":
            break
        close = _find_closer(src, close + 1, limit, closer)
    else:
        return False
    if opener.startswith("\\") and re.fullmatch(
        r"[A-Za-z]{2,}", src[inner_start:close]
    ):
        return False
    if close == -1 or close == inner_start:
        return False
    stop = close + len(closer)
    if not silent:
        token = state.push("math_inline", "", 0)
        token.content = src[inner_start:close]
        token.markup = opener
        token.meta = {"raw": src[pos:stop]}
    state.pos = stop
    return True


def convert_math(inner: str) -> str | None:
    """Translate simple expressions to Unicode, or None to keep the source literally."""
    s = inner.strip()
    if not s or len(inner) > _MATH_MAX or len(inner.encode("utf-8")) > _MATH_MAX:
        return None
    out = []
    i = 0
    while i < len(s):
        ch = s[i]
        if ch == "\\":
            command = re.match(r"\\([A-Za-z]+)", s[i:])
            if command and command[1] == "frac":
                # Atomic operands and explicit grouping preserve precedence.
                args = re.match(
                    r"\{([A-Za-z]|[0-9]+)\}\{([A-Za-z]|[0-9]+)\}",
                    s[i + len(command[0]) :],
                )
                if not args:
                    return None
                # A whole number followed by a numeric fraction may be a mixed number.
                if (
                    args[1].isdigit()
                    and args[2].isdigit()
                    and re.search(r"[0-9]\s*\Z", "".join(out))
                ):
                    return None
                out.append(f"({args[1]}/{args[2]})")
                i += len(command[0]) + len(args[0])
            elif command and command[1] == "xrightarrow":
                arg = re.match(r"\{([^{}]+)\}", s[i + len(command[0]) :])
                # Flat labels cannot recurse into another braced command.
                label = convert_math(arg[1]) if arg else None
                if not arg or not label:
                    return None
                out.append(f"—[{label}]→")
                i += len(command[0]) + len(arg[0])
            elif command and command[1] in _COMMANDS:
                out.append(_COMMANDS[command[1]])
                i += len(command[0])
            elif i + 1 < len(s) and s[i + 1] in "%,;: ":
                out.append("%" if s[i + 1] == "%" else " ")
                i += 2
            else:
                return None
        elif (
            s.startswith("{,}", i)
            and 0 < i < len(s) - 3
            and s[i - 1] in "0123456789"
            and s[i + 3] in "0123456789"
        ):
            out.append(",")
            i += 3
        elif ch in "^_":
            table = _SUPERSCRIPT if ch == "^" else _SUBSCRIPT
            script = re.match(r"[\^_](?:\{([^{}]*)\}|(.))", s[i:], re.DOTALL)
            if not out or not script:
                return None
            arg = script[1] if script[1] is not None else script[2]
            if not arg or any(c not in table for c in arg):
                return None
            out.append("".join(table[c] for c in arg))
            i += len(script[0])
        elif ch.isalpha():
            end = i + 1
            while end < len(s) and s[end].isalpha():
                end += 1
            word = s[i:end]
            if len(word) > 2 and word not in _MATH_WORDS:
                return None
            out.append(word)
            i = end
        elif ch.isnumeric() or ch.isspace() or ch in "*+-=<>()[].,;:/|!'?":
            out.append(ch)
            i += 1
        else:
            return None
    return " ".join("".join(out).split()).replace("⌊ ", "⌊").replace(" ⌋", "⌋") or None


_CITATION = re.compile(r"【(\d{1,4})(?:[:：]\d{1,4})?†[^【】\n]{0,200}】")


def replace_citations(text: str) -> str:
    return _CITATION.sub(r"[\1]", text)


_CALLOUT = re.compile(r"\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\][ \t]*", re.IGNORECASE)


def callout(text: str) -> re.Match[str] | None:
    return _CALLOUT.match(text)


_TRACKING_KEYS = frozenset(
    {
        "utm_source",
        "utm_medium",
        "utm_campaign",
        "utm_term",
        "utm_content",
        "utm_id",
        "utm_name",
        "utm_source_platform",
        "utm_creative_format",
        "utm_marketing_tactic",
    }
)
_SENSITIVE_KEY = re.compile(
    r"^(?:x-amz-|x-goog-|x-ms-|x-cos-|x-oss-)|sig|token|key|auth|secret|hmac|hash|expires|"
    r"policy|credential|password|session|nonce|^(?:code|state|jwt|sid|se|sp|sv|sr|st|skoid|ske)$",
    re.IGNORECASE,
)
_QUERY_PART = re.compile(r"([A-Za-z0-9._\[\]-]+)(?:=[^&;=#\s]*)?")


def strip_tracking(url: str) -> str:
    """Remove known utm_* keys; preserve the URL whenever the query is uncertain."""
    match = re.fullmatch(r"(https?://[^?#]*)\?([^#]*)(#.*)?", url, re.IGNORECASE)
    if (
        len(url) > 4096
        or not match
        or not match[2]
        or re.search(r"%(?![0-9A-Fa-f]{2})", url)
    ):
        return url
    base, query, fragment = match[1], match[2], match[3] or ""
    parts = query.split("&")
    if len(parts) > 256:
        return url
    keys = []
    for part in parts:
        parsed = _QUERY_PART.fullmatch(part)
        if not parsed or _SENSITIVE_KEY.search(parsed[1]):
            return url
        keys.append(parsed[1].lower())
    kept = [p for p, k in zip(parts, keys) if k not in _TRACKING_KEYS]
    if len(kept) == len(parts):
        return url
    return base + ("?" + "&".join(kept) if kept else "") + fragment


_BARE_URL = re.compile(r"https?://[^\s<>\"'`﻿]+", re.IGNORECASE)
_PAIRS = (("(", ")"), ("[", "]"), ("{", "}"))


def trim_url(url: str) -> str:
    """Drop sentence punctuation and closing brackets without a matching opener."""
    excess = {close: url.count(close) - url.count(open_) for open_, close in _PAIRS}
    end = len(url)
    while end:
        last = url[end - 1]
        if excess.get(last, 0) > 0:
            excess[last] -= 1
        elif last not in ".,;:!?'":
            break
        end -= 1
    return url[:end]


def bare_urls(text: str):
    """Yield (start, end, url) for bare HTTP URLs that begin at a word boundary."""
    for match in _BARE_URL.finditer(text):
        if match.start() and text[match.start() - 1].isalnum():
            continue
        url = trim_url(match[0])
        if "://" in url and len(url) > url.index("://") + 3:
            yield match.start(), match.start() + len(url), url


def table_rule(state: StateBlock, start: int, end: int, silent: bool) -> bool:
    """Keep the original rows when markdown-it would drop or synthesize cells."""
    first = len(state.tokens)
    if not table(state, start, end, silent):
        return False
    if silent:
        return True
    lines = [getLine(state, i) for i in range(start, state.line)]

    def width(line: str) -> int:
        cells = escapedSplit(line.strip())
        return len(cells) - int(cells[0] == "") - int(cells[-1] == "")

    expected = width(lines[0])
    if any(width(row) != expected for row in lines[2:]):
        state.tokens[first].meta["original_rows"] = lines
    return True
