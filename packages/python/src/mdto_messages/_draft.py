"""Opt-in AI draft helpers. Every rewrite is bounded and fails closed to the source."""

import re
import unicodedata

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

_SUPERSCRIPT = dict(
    zip(
        "0123456789+-=()niabcdefghjklmoprtuvwxyz",
        "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱᵃᵇᶜᵈᵉᶠᵍʰʲᵏˡᵐᵒᵖʳᵗᵘᵛʷˣʸᶻ",
    )
)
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
    "epsilon": "ϵ",
    "theta": "θ",
    "lambda": "λ",
    "mu": "μ",
    "pi": "π",
    "sigma": "σ",
    "tau": "τ",
    "phi": "ϕ",
    "omega": "ω",
    "Delta": "Δ",
    "Sigma": "Σ",
    "Omega": "Ω",
    "zeta": "ζ",
    "eta": "η",
    "iota": "ι",
    "kappa": "κ",
    "nu": "ν",
    "xi": "ξ",
    "omicron": "ο",
    "rho": "ρ",
    "upsilon": "υ",
    "chi": "χ",
    "psi": "ψ",
    "varepsilon": "ε",
    "vartheta": "ϑ",
    "varphi": "φ",
    "varrho": "ϱ",
    "varpi": "ϖ",
    "varsigma": "ς",
    "Gamma": "Γ",
    "Theta": "Θ",
    "Lambda": "Λ",
    "Xi": "Ξ",
    "Pi": "Π",
    "Upsilon": "Υ",
    "Phi": "Φ",
    "Psi": "Ψ",
    "int": "∫",
    "iint": "∬",
    "iiint": "∭",
    "oint": "∮",
    "prod": "∏",
    "coprod": "∐",
    "bigcup": "⋃",
    "bigcap": "⋂",
    "nabla": "∇",
    "ell": "ℓ",
    "hbar": "ℏ",
    "Re": "ℜ",
    "Im": "ℑ",
    "prime": "′",
    "degree": "°",
    "circ": "∘",
    "angle": "∠",
    "perp": "⊥",
    "parallel": "∥",
    "triangle": "△",
    "forall": "∀",
    "exists": "∃",
    "nexists": "∄",
    "emptyset": "∅",
    "varnothing": "∅",
    "subset": "⊂",
    "supset": "⊃",
    "subseteq": "⊆",
    "supseteq": "⊇",
    "notin": "∉",
    "ni": "∋",
    "cup": "∪",
    "cap": "∩",
    "setminus": "∖",
    "mid": "∣",
    "land": "∧",
    "lor": "∨",
    "wedge": "∧",
    "vee": "∨",
    "neg": "¬",
    "top": "⊤",
    "bot": "⊥",
    "equiv": "≡",
    "sim": "∼",
    "simeq": "≃",
    "cong": "≅",
    "propto": "∝",
    "ll": "≪",
    "gg": "≫",
    "lt": "<",
    "gt": ">",
    "div": "÷",
    "ast": "∗",
    "star": "⋆",
    "bullet": "•",
    "oplus": "⊕",
    "otimes": "⊗",
    "odot": "⊙",
    "mapsto": "↦",
    "gets": "←",
    "Leftarrow": "⇐",
    "Leftrightarrow": "⇔",
    "implies": "⇒",
    "iff": "⇔",
    "longrightarrow": "⟶",
    "longleftarrow": "⟵",
    "Longrightarrow": "⟹",
    "uparrow": "↑",
    "downarrow": "↓",
    "nearrow": "↗",
    "searrow": "↘",
    "dots": "…",
    "vdots": "⋮",
    "ddots": "⋱",
    "langle": "⟨",
    "rangle": "⟩",
    "lceil": "⌈",
    "rceil": "⌉",
    "vert": "|",
    "Vert": "‖",
    "lvert": "|",
    "rvert": "|",
    "lVert": "‖",
    "rVert": "‖",
    "lbrace": "{",
    "rbrace": "}",
    "sin": "sin",
    "cos": "cos",
    "tan": "tan",
    "cot": "cot",
    "sec": "sec",
    "csc": "csc",
    "arcsin": "arcsin",
    "arccos": "arccos",
    "arctan": "arctan",
    "sinh": "sinh",
    "cosh": "cosh",
    "tanh": "tanh",
    "coth": "coth",
    "log": "log",
    "ln": "ln",
    "lg": "lg",
    "exp": "exp",
    "lim": "lim",
    "max": "max",
    "min": "min",
    "mod": "mod",
    "det": "det",
    "dim": "dim",
    "gcd": "gcd",
    "sup": "sup",
    "inf": "inf",
    "arg": "arg",
    "ker": "ker",
    "deg": "deg",
    "hom": "hom",
    "Pr": "Pr",
    "quad": " ",
    "qquad": " ",
    "enspace": " ",
    "thinspace": " ",
    "medspace": " ",
    "thickspace": " ",
    "bmod": "mod",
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
        scalar = (
            opener == "$"
            and re.fullmatch("[0-9]+", src[inner_start:close])
            and re.fullmatch(
                r"[^.!?\n$]{0,120} (Radius von|Radius|größer als|kleiner als|gleich|gegen|radius of|greater than|less than|equal to|approaches|tends to) ",
                state.pending,
            )
            and state.tokens
            and state.tokens[-1].type == "math_inline"
            and re.search(r"[=<>]|\\(?:ge|le|pi)\b", state.tokens[-1].content)
        )
        token = state.push("math_inline", "", 0)
        token.content = src[inner_start:close]
        token.markup = "" if scalar else opener
        token.meta = {"raw": src[pos:stop]}
    state.pos = stop
    return True


_BLACKBOARD = dict(zip("RCNZQPH", "ℝℂℕℤℚℙℍ"))


def _operand(value: str) -> str:
    if (
        value == "∞"
        or re.fullmatch("[0-9]+", value)
        or (value[0].isalpha() and all(x in "⁰¹²³⁴⁵⁶⁷⁸⁹₀₁₂₃₄₅₆₇₈₉" for x in value[1:]))
    ):
        return value
    return f"({value})"


def convert_math(inner: str) -> str | None:
    """Parse bounded groups with a shared cursor. Reject the entire span on failure."""
    if len(inner) > _MATH_MAX or len(inner.encode()) > _MATH_MAX:
        return None
    i = 0

    markup = re.compile(r"<(?:/?[A-Za-z]|[!@#])[^<>]*>")
    if markup.search(inner):
        return None

    env = re.fullmatch(
        r"\s*\\begin\{(aligned|matrix|pmatrix|bmatrix)\}(.*)\\end\{\1\}\s*",
        inner,
        re.DOTALL,
    )
    if env:
        kind, contents = env.groups()
        if r"\begin" in contents:
            return None
        rows = []
        width = None
        for row in contents.split(r"\\"):
            if rows and row.lstrip().startswith("["):
                return None
            if kind == "aligned":
                value = convert_math(row.replace("&", " "))
                if not value:
                    return None
                rows.append(value)
            else:
                cells = []
                for cell in row.split("&"):
                    value = convert_math(cell)
                    if not value or "," in value or ";" in value:
                        return None
                    cells.append(value)
                if width is not None and width != len(cells):
                    return None
                width = len(cells)
                rows.append(", ".join(cells))
        matrix = "; ".join(rows)
        if markup.search(matrix):
            return None
        if kind == "aligned":
            return matrix
        return f"({matrix})" if kind == "pmatrix" else f"[{matrix}]"

    def append_symbol(out: str, value: str, named: bool) -> str:
        if named and out and out[-1].isalnum():
            out += " "
        out += value
        if named and i < len(inner) and (inner[i].isalnum() or inner[i] == "\\"):
            out += " "
        return out

    def spaces():
        nonlocal i
        while i < len(inner) and inner[i].isspace():
            i += 1

    def argument(depth: int, single: bool = False) -> str | None:
        nonlocal i
        spaces()
        if inner.startswith("{", i):
            i += 1
            return parse(depth + 1)
        if not single or i >= len(inner):
            return None
        if inner[i].isalnum():
            i += 1
            return inner[i - 1]
        token = re.match(r"\\([A-Za-z]+)", inner[i:])
        if not token:
            return None
        i += len(token[0])
        return _COMMANDS.get(token[1])

    def parse(depth: int) -> str | None:
        nonlocal i
        if depth > 16:
            return None
        out = ""
        while i < len(inner) and inner[i] != "}":
            ch = inner[i]
            i += 1
            if ch == "\\":
                command = re.match("[A-Za-z]+", inner[i:])
                if not command:
                    if i >= len(inner) or inner[i] not in "%{}|,;: !":
                        return None
                    esc = inner[i]
                    i += 1
                    out += " " if esc in ",;: " else {"!": "", "|": "‖"}.get(esc, esc)
                    continue
                name = command[0]
                i += len(name)
                if re.fullmatch(r"left|right|[bB]igg?[lrm]?", name):
                    spaces()
                    if not re.match(
                        r"[()[\]|]|\\(?:[{}|]|[lr]?(?:angle|floor|ceil|brace|vert|Vert)\b)",
                        inner[i:],
                    ):
                        return None
                elif name in ("text", "operatorname", "mathrm"):
                    text = re.match(r"\s*\{([^{}]+)\}", inner[i:])
                    if not text or not all(
                        c.isalnum()
                        or c in " .,;:!?'+=()/-"
                        or unicodedata.category(c).startswith("M")
                        for c in text[1]
                    ):
                        return None
                    i += len(text[0])
                    out = append_symbol(out, text[1], name == "operatorname")
                elif name == "sqrt":
                    spaces()
                    index = re.match(r"\[([0-9]+)\]", inner[i:])
                    if index:
                        i += len(index[0])
                    degree = index[1] if index else "2"
                    radicand = argument(depth)
                    if not radicand:
                        return None
                    out += {"2": "√", "3": "∛", "4": "∜"}.get(
                        degree, f"root[{degree}]"
                    ) + f"({radicand})"
                elif name in ("frac", "tfrac", "dfrac", "binom"):
                    a, b = argument(depth), argument(depth)
                    if not a or not b:
                        return None
                    if name == "binom":
                        out += f"C({a}, {b})"
                    else:
                        if (
                            re.fullmatch("[0-9]+", a)
                            and re.fullmatch("[0-9]+", b)
                            and re.search(r"[0-9]\s*$", out)
                        ):
                            return None
                        out += f"({_operand(a)}/{_operand(b)})"
                elif name in ("mathbb", "xrightarrow", "xleftarrow"):
                    label = argument(depth)
                    if not label:
                        return None
                    if name == "mathbb":
                        if label not in _BLACKBOARD:
                            return None
                        out += _BLACKBOARD[label]
                    else:
                        out += (
                            f"—[{label}]→" if name == "xrightarrow" else f"←[{label}]—"
                        )
                elif name in _COMMANDS:
                    value = _COMMANDS[name]
                    out = append_symbol(out, value, value.isascii() and value.isalpha())
                else:
                    return None
            elif ch in "^_":
                out = out.rstrip()
                arg = argument(depth, True)
                if not out or not arg:
                    return None
                if ch == "^" and arg in ("∘", "′"):
                    out += "°" if arg == "∘" else "′"
                    continue
                table = _SUPERSCRIPT if ch == "^" else _SUBSCRIPT
                if ch == "_" and out.endswith("lim"):
                    out += f"({arg})"
                elif (
                    ch == "_"
                    and out[-1] in "∫∬∭∮∑∏⋃⋂"
                    and re.match(r"\s*\^", inner[i:])
                ):
                    spaces()
                    i += 1
                    upper = argument(depth, True)
                    if not upper:
                        return None
                    if (
                        out.endswith("∑")
                        and all(x in _SUBSCRIPT for x in arg)
                        and all(x in _SUPERSCRIPT for x in upper)
                    ):
                        out += "".join(_SUBSCRIPT[x] for x in arg) + "".join(
                            _SUPERSCRIPT[x] for x in upper
                        )
                    else:
                        out += f"[{arg}, {upper}]"
                else:
                    out += (
                        "".join(table[x] for x in arg)
                        if all(x in table for x in arg)
                        else f"{ch}({arg})"
                    )
            elif (
                ch == "{"
                and i >= 2
                and inner[i - 2] in "0123456789"
                and re.match(r",\}[0-9]", inner[i:])
            ):
                out += ","
                i += 2
            elif ch.isalpha():
                start = i - 1
                while i < len(inner) and inner[i].isalpha():
                    i += 1
                word = inner[start:i]
                if len(word) > 2 and word not in _MATH_WORDS:
                    return None
                out += word
            elif (
                ch.isnumeric()
                or ch.isspace()
                or ch in "*+-=<>()[].,;:/|!'?∞≤≥≠±×÷·→∈∫∑−"
            ):
                out += ch
            else:
                return None
        if depth:
            if i >= len(inner):
                return None
            i += 1
        elif i != len(inner):
            return None
        out = " ".join(out.split())
        for left, right in zip("⌊([", "⌋)]"):
            out = out.replace(left + " ", left).replace(" " + right, right)
        return out or None

    result = parse(0)
    return result if result and not markup.search(result) else None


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
