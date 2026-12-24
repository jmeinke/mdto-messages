// Opt-in readability helpers for AI-generated drafts. Every function here is
// pure and bounded; callers only apply them to prose, never to code, raw HTML
// or link destinations other than the tracking-parameter pass.
import type { TokenizerExtension } from "marked";
import { normalizeLink } from "./links.js";

/** Maximum UTF-8 bytes interpreted as math; longer pairs remain source text. */
const MATH_LIMIT = 1024;
const SUPERSCRIPT: Record<string, string> = {
  "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴",
  "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹",
  "+": "⁺", "-": "⁻", "=": "⁼", "(": "⁽", ")": "⁾", n: "ⁿ", i: "ⁱ",
  a: "ᵃ", b: "ᵇ", c: "ᶜ", d: "ᵈ", e: "ᵉ", f: "ᶠ", g: "ᵍ", h: "ʰ", j: "ʲ", k: "ᵏ", l: "ˡ", m: "ᵐ", o: "ᵒ", p: "ᵖ", r: "ʳ", t: "ᵗ", u: "ᵘ", v: "ᵛ", w: "ʷ", x: "ˣ", y: "ʸ", z: "ᶻ",
};
const SUBSCRIPT: Record<string, string> = {
  "0": "₀", "1": "₁", "2": "₂", "3": "₃", "4": "₄",
  "5": "₅", "6": "₆", "7": "₇", "8": "₈", "9": "₉",
  "+": "₊", "-": "₋", "=": "₌", "(": "₍", ")": "₎",
  a: "ₐ", e: "ₑ", h: "ₕ", i: "ᵢ", j: "ⱼ", k: "ₖ", l: "ₗ", m: "ₘ",
  n: "ₙ", o: "ₒ", p: "ₚ", r: "ᵣ", s: "ₛ", t: "ₜ", u: "ᵤ", v: "ᵥ", x: "ₓ",
};
const COMMANDS: Record<string, string> = {
  "to": "→", "rightarrow": "→", "leftarrow": "←", "Rightarrow": "⇒", "leftrightarrow": "↔",
  "approx": "≈", "times": "×", "cdot": "·", "pm": "±", "mp": "∓",
  "le": "≤", "leq": "≤", "ge": "≥", "geq": "≥", "ne": "≠",
  "neq": "≠", "lfloor": "⌊", "rfloor": "⌋", "infty": "∞", "ldots": "…",
  "cdots": "⋯", "sum": "∑", "partial": "∂", "in": "∈", "alpha": "α",
  "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ϵ", "theta": "θ",
  "lambda": "λ", "mu": "μ", "pi": "π", "sigma": "σ", "tau": "τ",
  "phi": "ϕ", "omega": "ω", "Delta": "Δ", "Sigma": "Σ", "Omega": "Ω",
  "zeta": "ζ", "eta": "η", "iota": "ι", "kappa": "κ", "nu": "ν",
  "xi": "ξ", "omicron": "ο", "rho": "ρ", "upsilon": "υ", "chi": "χ",
  "psi": "ψ", "varepsilon": "ε", "vartheta": "ϑ", "varphi": "φ", "varrho": "ϱ",
  "varpi": "ϖ", "varsigma": "ς", "Gamma": "Γ", "Theta": "Θ", "Lambda": "Λ",
  "Xi": "Ξ", "Pi": "Π", "Upsilon": "Υ", "Phi": "Φ", "Psi": "Ψ",
  "int": "∫", "iint": "∬", "iiint": "∭", "oint": "∮", "prod": "∏",
  "coprod": "∐", "bigcup": "⋃", "bigcap": "⋂", "nabla": "∇", "ell": "ℓ",
  "hbar": "ℏ", "Re": "ℜ", "Im": "ℑ", "prime": "′", "degree": "°",
  "circ": "∘", "angle": "∠", "perp": "⊥", "parallel": "∥", "triangle": "△",
  "forall": "∀", "exists": "∃", "nexists": "∄", "emptyset": "∅", "varnothing": "∅",
  "subset": "⊂", "supset": "⊃", "subseteq": "⊆", "supseteq": "⊇", "notin": "∉",
  "ni": "∋", "cup": "∪", "cap": "∩", "setminus": "∖", "mid": "∣",
  "land": "∧", "lor": "∨", "wedge": "∧", "vee": "∨", "neg": "¬",
  "top": "⊤", "bot": "⊥", "equiv": "≡", "sim": "∼", "simeq": "≃",
  "cong": "≅", "propto": "∝", "ll": "≪", "gg": "≫", "lt": "<",
  "gt": ">", "div": "÷", "ast": "∗", "star": "⋆", "bullet": "•",
  "oplus": "⊕", "otimes": "⊗", "odot": "⊙", "mapsto": "↦", "gets": "←",
  "Leftarrow": "⇐", "Leftrightarrow": "⇔", "implies": "⇒", "iff": "⇔", "longrightarrow": "⟶",
  "longleftarrow": "⟵", "Longrightarrow": "⟹", "uparrow": "↑", "downarrow": "↓", "nearrow": "↗",
  "searrow": "↘", "dots": "…", "vdots": "⋮", "ddots": "⋱", "langle": "⟨",
  "rangle": "⟩", "lceil": "⌈", "rceil": "⌉", "vert": "|", "Vert": "‖",
  "lvert": "|", "rvert": "|", "lVert": "‖", "rVert": "‖", "lbrace": "{",
  "rbrace": "}", "sin": "sin", "cos": "cos", "tan": "tan", "cot": "cot",
  "sec": "sec", "csc": "csc", "arcsin": "arcsin", "arccos": "arccos", "arctan": "arctan",
  "sinh": "sinh", "cosh": "cosh", "tanh": "tanh", "coth": "coth", "log": "log",
  "ln": "ln", "lg": "lg", "exp": "exp", "lim": "lim", "max": "max",
  "min": "min", "mod": "mod", "det": "det", "dim": "dim", "gcd": "gcd",
  "sup": "sup", "inf": "inf", "arg": "arg", "ker": "ker", "deg": "deg",
  "hom": "hom", "Pr": "Pr", "quad": " ", "qquad": " ", "enspace": " ",
  "thinspace": " ", "medspace": " ", "thickspace": " ", "bmod": "mod",
};
const mathWords = new Set(["sin", "cos", "tan", "log", "ln", "exp", "lim", "max", "min", "mod"]);
const utf8 = new TextEncoder();
const plainMath = /^[\p{L}\p{N}\s*+\-=<>()[\],.;:/|!'?]$/u;

// Recursive groups share one cursor. A failed child rejects the whole span.
const blackboard = new Map(Object.entries({ R:"ℝ", C:"ℂ", N:"ℕ", Z:"ℤ", Q:"ℚ", P:"ℙ", H:"ℍ" }));
const size = /^(?:left|right|[bB]igg?[lrm]?)$/;
const bound = /[∫∬∭∮∑∏⋃⋂]$/;
function operand(value: string) {
  return /^(?:\d+|\p{L}[⁰¹²³⁴⁵⁶⁷⁸⁹₀-₉]*|∞)$/u.test(value) ? value : "(" + value + ")";
}

export function convertMath(body: string): string | undefined {
  if (body.length > MATH_LIMIT || utf8.encode(body).length > MATH_LIMIT) return;
  const markup = /<(?:\/?[A-Za-z]|[!@#])[^<>]*>/;
  if (markup.test(body)) return;
  // Only a complete, non-nested environment may introduce rows and cells.
  const env = /^\s*\\begin\{(aligned|matrix|pmatrix|bmatrix)\}([\s\S]*)\\end\{\1\}\s*$/.exec(body);
  if (env) {
    const [, kind, contents] = env;
    if (contents.includes("\\begin")) return;
    const rows: string[] = [];
    let width: number | undefined;
    for (const row of contents.split("\\\\")) {
      if (rows.length && row.trimStart().startsWith("[")) return;
      if (kind === "aligned") {
        const value = convertMath(row.replaceAll("&", " "));
        if (!value) return;
        rows.push(value);
      } else {
        const cells = row.split("&").map(convertMath);
        width ??= cells.length;
        if (width !== cells.length || cells.some(cell => !cell || /[,;]/.test(cell))) return;
        rows.push(cells.join(", "));
      }
    }
    const matrix = rows.join("; ");
    if (markup.test(matrix)) return;
    if (kind === "aligned") return matrix;
    return kind === "pmatrix" ? "(" + matrix + ")" : "[" + matrix + "]";
  }
  let i = 0;
  function spaces() {
    while (i < body.length && /\s/u.test(body[i])) i++;
  }
  function argument(depth: number, single = false): string | undefined {
    spaces();
    if (body[i] === "{") {
      i++;
      return parse(depth + 1);
    }
    if (!single) return;
    const token = /^(?:\\[A-Za-z]+|[\p{L}\p{N}])/u.exec(body.slice(i))?.[0];
    if (!token) return;
    i += token.length;
    return token.startsWith("\\") ? symbol(token.slice(1)) : token;
  }
  function symbol(name: string) {
    return Object.hasOwn(COMMANDS, name) ? COMMANDS[name] : undefined;
  }
  function appendSymbol(out: string, value: string, named: boolean) {
    if (named && /[\p{L}\p{N}]$/u.test(out)) out += " ";
    out += value;
    if (named && /^[\p{L}\p{N}\\]/u.test(body.slice(i))) out += " ";
    return out;
  }
  function parse(depth: number): string | undefined {
    if (depth > 16) return;
    let out = "";
    while (i < body.length && body[i] !== "}") {
      const c = String.fromCodePoint(body.codePointAt(i)!);
      i += c.length;
      if (c === "\\") {
        const name = /^[A-Za-z]+/.exec(body.slice(i))?.[0];
        if (!name) {
          const escaped = body[i++];
          if (!escaped || !"%{}|,;: !".includes(escaped)) return;
          out += escaped === "!" ? "" : escaped === "|" ? "‖" : ",;: ".includes(escaped) ? " " : escaped;
          continue;
        }
        i += name.length;
        if (size.test(name)) {
          spaces();
          if (!/^(?:[()[\]|]|\\(?:[{}|]|[lr]?(?:angle|floor|ceil|brace|vert|Vert)\b))/.test(body.slice(i))) return;
        } else if (name === "text" || name === "operatorname" || name === "mathrm") {
          const text = /^\s*\{([\p{L}\p{M}\p{N} .,;:!?'+=()/-]+)\}/u.exec(body.slice(i));
          if (!text) return;
          i += text[0].length;
          out = appendSymbol(out, text[1], name === "operatorname");
        } else if (name === "sqrt") {
          spaces();
          const index = /^\[([0-9]+)\]/.exec(body.slice(i));
          if (index) i += index[0].length;
          const radicand = argument(depth);
          if (!radicand) return;
          const degree = index?.[1] ?? "2";
          out += (degree === "2" ? "√" : degree === "3" ? "∛" : degree === "4" ? "∜" : "root[" + degree + "]") + "(" + radicand + ")";
        } else if (/^(?:[dt]?frac|binom)$/.test(name)) {
          const a = argument(depth), b = argument(depth);
          if (!a || !b) return;
          if (name === "binom") out += "C(" + a + ", " + b + ")";
          else {
            if (/^\d+$/.test(a) && /^\d+$/.test(b) && /\d\s*$/.test(out)) return;
            out += "(" + operand(a) + "/" + operand(b) + ")";
          }
        } else if (name === "mathbb" || name === "xrightarrow" || name === "xleftarrow") {
          const label = argument(depth);
          if (!label) return;
          if (name === "mathbb") {
            const letter = blackboard.get(label);
            if (!letter) return;
            out += letter;
          } else out += name === "xrightarrow" ? "—[" + label + "]→" : "←[" + label + "]—";
        } else {
          const value = symbol(name);
          if (value === undefined) return;
          out = appendSymbol(out, value, /^[A-Za-z]+$/.test(value));
        }
      } else if (c === "^" || c === "_") {
        if (!out.trim()) return;
        const arg = argument(depth, true);
        if (!arg) return;
        if (c === "^" && (arg === "∘" || arg === "′")) {
          out += arg === "∘" ? "°" : "′";
          continue;
        }
        const map = c === "^" ? SUPERSCRIPT : SUBSCRIPT;
        const chars = Array.from(arg);
        out = out.trimEnd();
        if (c === "_" && out.endsWith("lim")) out += "(" + arg + ")";
        else if (c === "_" && bound.test(out) && /^\s*\^/.test(body.slice(i))) {
          spaces();
          i++;
          const upper = argument(depth, true);
          if (!upper) return;
          if (out.endsWith("∑") && chars.every(x => SUBSCRIPT[x]) && Array.from(upper).every(x => SUPERSCRIPT[x]))
            out += chars.map(x => SUBSCRIPT[x]).join("") + Array.from(upper, x => SUPERSCRIPT[x]).join("");
          else out += "[" + arg + ", " + upper + "]";
        } else out += chars.every(x => map[x]) ? chars.map(x => map[x]).join("") : c + "(" + arg + ")";
      } else if (c === "{" && /\d/.test(body[i-2] ?? "") && /^,}\d/.test(body.slice(i))) {
        out += ",";
        i += 2;
      } else if (/\p{L}/u.test(c)) {
        const word = /^\p{L}+/u.exec(body.slice(i-c.length))![0];
        if (Array.from(word).length > 2 && !mathWords.has(word)) return;
        out += word;
        i += word.length-c.length;
      } else if (plainMath.test(c) || "∞≤≥≠±×÷·→∈∫∑−".includes(c)) out += c;
      else return;
    }
    if (depth ? body[i++] !== "}" : i !== body.length) return;
    return out.trim().replace(/\s+/gu, " ").replace(/([⌊([]) /g, "$1").replace(/ ([⌋)\]])/g, "$1") || undefined;
  }
  const result = parse(0);
  return result && !markup.test(result) ? result : undefined;
}

interface MathMatch {
  raw: string;
  body: string;
}

/** Match one paired math span at the start of `src`. */
export function matchMath(src: string): MathMatch | undefined {
  let open: string, close: string;
  if (src.startsWith("$$")) open = close = "$$";
  else if (src[0] === "$") open = close = "$";
  else if (src.startsWith("\\(")) [open, close] = ["\\(", "\\)"];
  else if (src.startsWith("\\[")) [open, close] = ["\\[", "\\]"];
  else return undefined;
  // Stop at the next delimiter, nested bracket opener or code boundary.
  // Long paired expressions can then be emitted verbatim without a second parse.
  const markers = open === "$" || open === "$$"
    ? (open === "$" ? /[$`\n]/g : /\$\$|`|\n\s*\n/g)
    : (open === "\\(" ? /\\[()]|`|\n/g : /\\[\[\]]|`|\n\s*\n/g);
  markers.lastIndex = open.length;
  let marker = markers.exec(src);
  while (marker?.[0] === close && open.startsWith("$") && src[marker.index - 1] === "\\")
    marker = markers.exec(src);
  const end = marker?.[0] === close ? marker.index : -1;
  if (end < 0) return undefined;
  const body = src.slice(open.length, end);
  if (!body.trim() || body.includes("\n\n")) return undefined;
  if (open === "$") {
    // Pandoc's rule keeps ordinary currency such as "$5 and $10" literal.
    if (/^[0-9.,]+$/.test(body)) return { raw: src.slice(0, end + 1), body: "" };
    if (/\s/u.test(body[0]) || /\s/u.test(body[body.length - 1])) return;
    if (/[0-9$]/.test(src[end + 1] ?? "")) return;
  } else if (open.startsWith("\\") && /^[A-Za-z]{2,}$/.test(body)) {
    // An escaped bracket pair such as \[note\] is not mathematics.
    return undefined;
  }
  return { raw: src.slice(0, end + close.length), body };
}

function mathOpener(src: string, i: number): boolean {
  if (src[i] === "\\") return src[i + 1] === "(" || src[i + 1] === "[";
  if (i > 0 && /[\p{L}\p{N}\\$]/u.test(src[i - 1])) return false;
  const next = src[i + 1];
  return next !== undefined && !/\s/u.test(next);
}

/** Bare web URL at the start of `src`, without trailing sentence
 * punctuation or an unmatched closing bracket. */
export function matchBareUrl(src: string): string | undefined {
  const match = /^(?:https?:\/\/|www\.)[^\s\u0085﻿<>"`]+/i.exec(src);
  if (!match) return undefined;
  const source = match[0];
  const pairs: Record<string, string> = { ")": "(", "]": "[", "}": "{" };
  const excess = new Map<string, number>();
  for (const [close, open] of Object.entries(pairs)) {
    excess.set(close, source.split(close).length - source.split(open).length);
  }
  let end = source.length;
  while (end) {
    const last = source[end - 1];
    if ((excess.get(last) ?? 0) > 0) {
      excess.set(last, excess.get(last)! - 1);
    } else if (!".,:;!?'".includes(last)) {
      break;
    }
    end--;
  }
  const url = source.slice(0, end);
  // A scheme-less web address stays literal, just as it did before this pass.
  const destination = /^www\./i.test(url) ? "https://" + url : url;
  return normalizeLink(destination) ? url : undefined;
}

/** Inline tokenizer extensions that only run when aiDraft is enabled. The URL
 * rule is registered first so math delimiters inside a bare URL stay literal. */
export const draftExtensions: TokenizerExtension[] = [
  {
    name: "draftUrl",
    level: "inline",
    start(src: string) {
      const index = src.search(/https?:\/\/|\bwww\./i);
      return index < 0 ? undefined : index;
    },
    tokenizer(src: string) {
      const url = matchBareUrl(src);
      return url ? { type: "draftUrl", raw: url, text: url } : undefined;
    },
  },
  {
    name: "draftMath",
    level: "inline",
    start(src: string) {
      const candidate = /\$|\\[([]/g;
      for (let m; (m = candidate.exec(src)); )
        if (mathOpener(src, m.index)) return m.index;
      return undefined;
    },
    tokenizer(src, tokens) {
      // Marked passes the unconsumed suffix here. Its start hint alone has
      // no access to the character preceding a dollar at suffix index zero.
      const previous = tokens.at(-1)?.raw;
      if (src[0] === "$" && src[1] !== "$" && previous && /[\p{L}\p{N}$]$/u.test(previous))
        return undefined;
      const match = matchMath(src);
      // Resolve an integer only after a nearby equation in this sentence.
      const prior = tokens.at(-2);
      if (match && !match.body && /^\$[0-9]+\$$/.test(match.raw)
        && prior?.type === "draftMath" && /[=<>]|\\(?:ge|le|pi)\b/.test(prior.raw)
        && previous && /^[^.!?\n$]{0,120} (Radius von|Radius|größer als|kleiner als|gleich|gegen|radius of|greater than|less than|equal to|approaches|tends to) $/u.test(previous))
        match.body = match.raw.slice(1, -1);
      return match
        ? { type: "draftMath", raw: match.raw, text: match.body }
        : undefined;
    },
  },
];

const trackingKeys = new Set([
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
]);
// Any key that may carry a signature or credential keeps the URL untouched.
const sensitiveKey =
  /^(?:x-amz-|x-goog-|x-ms-|x-cos-|x-oss-)|sig|token|auth|key|secret|credential|hmac|policy|expires|password|session|nonce|hash|^(?:code|state|jwt|sid|se|sp|sv|sr|st|skoid|ske)$/i;

/**
 * Remove known utm_* parameters from an ordinary http(s) URL. The functional
 * query keeps its original encoding and order, and the fragment is retained.
 * Signed, authenticated or unrecognized queries are returned unchanged.
 */
export function stripTracking(url: string): string {
  if (!/^https?:\/\//i.test(url) || url.length > 4096) return url;
  const hash = url.indexOf("#");
  const beforeHash = hash < 0 ? url : url.slice(0, hash);
  const fragment = hash < 0 ? "" : url.slice(hash);
  const mark = beforeHash.indexOf("?");
  if (mark < 0) return url;
  const query = beforeHash.slice(mark + 1);
  if (!query || query.includes(";") || /%(?![0-9a-f]{2})/i.test(url)) return url;
  const pairs = query.split("&");
  if (pairs.length > 256) return url;
  const kept: string[] = [];
  for (const pair of pairs) {
    const match = /^([A-Za-z0-9_.\-[\]]+)(?:=[^=]*)?$/.exec(pair);
    if (!match || sensitiveKey.test(match[1])) return url;
    const key = match[1];
    if (!trackingKeys.has(key.toLowerCase())) kept.push(pair);
  }
  if (kept.length === pairs.length) return url;
  return (
    beforeHash.slice(0, mark) +
    (kept.length ? "?" + kept.join("&") : "") +
    fragment
  );
}

/** Legacy assistant citations such as 【4†source】 become [4]. */
export function legacyCitations(text: string): string {
  return text.replace(/【(\d{1,4})(?:[†‡:][^【】\n]{0,200})?】/g, "[$1]");
}

const calloutLabels: Record<string, string> = {
  NOTE: "Note",
  TIP: "Tip",
  IMPORTANT: "Important",
  WARNING: "Warning",
  CAUTION: "Caution",
};
const calloutMarker = /^\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\][ \t]*(?=\s|$)/i;

/** The readable label for a GitHub-style callout marker, if `raw` starts with one. */
export function calloutLabel(raw: string): string | undefined {
  const match = calloutMarker.exec(raw);
  return match ? calloutLabels[match[1].toUpperCase()] : undefined;
}

/** Count Markdown cells before a parser pads or drops mismatched cells. */
export function tableWidth(line: string): number {
  const row = line.trim();
  let separators = 0;
  let escaped = false;
  let endsWithSeparator = false;
  for (const char of row) {
    endsWithSeparator = char === "|" && !escaped;
    if (endsWithSeparator) separators++;
    escaped = char === "\\" && !escaped;
  }
  return separators + 1 - Number(row.startsWith("|")) - Number(endsWithSeparator);
}

/** Source number of an ordered list item, such as 10 in "10. text". */
export function listNumber(raw: string): number | undefined {
  const match = /^[ \t]{0,3}(\d{1,9})[.)]/.exec(raw);
  return match ? Number(match[1]) : undefined;
}
