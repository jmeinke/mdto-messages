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
};
const SUBSCRIPT: Record<string, string> = {
  "0": "₀", "1": "₁", "2": "₂", "3": "₃", "4": "₄",
  "5": "₅", "6": "₆", "7": "₇", "8": "₈", "9": "₉",
  "+": "₊", "-": "₋", "=": "₌", "(": "₍", ")": "₎",
  a: "ₐ", e: "ₑ", h: "ₕ", i: "ᵢ", j: "ⱼ", k: "ₖ", l: "ₗ", m: "ₘ",
  n: "ₙ", o: "ₒ", p: "ₚ", r: "ᵣ", s: "ₛ", t: "ₜ", u: "ᵤ", v: "ᵥ", x: "ₓ",
};
const COMMANDS: Record<string, string> = {
  to: "→", rightarrow: "→", leftarrow: "←", Rightarrow: "⇒",
  leftrightarrow: "↔", approx: "≈", times: "×", cdot: "·", pm: "±",
  mp: "∓", le: "≤", leq: "≤", ge: "≥", geq: "≥", ne: "≠", neq: "≠",
  lfloor: "⌊", rfloor: "⌋", infty: "∞", ldots: "…", cdots: "⋯", sum: "∑", partial: "∂", in: "∈",
  alpha: "α", beta: "β", gamma: "γ", delta: "δ", epsilon: "ε",
  theta: "θ", lambda: "λ", mu: "μ", pi: "π", sigma: "σ", tau: "τ",
  phi: "φ", omega: "ω", Delta: "Δ", Sigma: "Σ", Omega: "Ω",
};
const mathWords = new Set(["sin", "cos", "tan", "log", "ln", "exp", "lim", "max", "min", "mod"]);
const utf8 = new TextEncoder();
const plainMath = /^[\p{L}\p{N}\s*+\-=<>()[\],.;:/|!'?]$/u;

/**
 * Convert a simple math expression to Unicode text. Returns undefined for
 * anything unknown or ambiguous so the caller can keep the source verbatim.
 */
export function convertMath(body: string): string | undefined {
  if (body.length > MATH_LIMIT || utf8.encode(body).length > MATH_LIMIT) return undefined;
  const word = /\p{L}+/uy;
  let out = "";
  for (let i = 0; i < body.length; ) {
    const c = String.fromCodePoint(body.codePointAt(i)!);
    if (c === "\\") {
      const escaped = body[i + 1];
      if (escaped === "%" || (escaped !== undefined && ",;: ".includes(escaped))) {
        out += escaped === "%" ? "%" : " ";
        i += 2;
        continue;
      }
      const command = /^\\([A-Za-z]{1,24})(?![A-Za-z])/.exec(
        body.slice(i, i + 26),
      );
      if (!command) return undefined;
      i += command[0].length;
      if (command[1] === "frac") {
        // Only atomic operands. Parentheses preserve precedence in x/(a/b) and (a/b)².
        const args = /^\{([A-Za-z]|[0-9]+)\}\{([A-Za-z]|[0-9]+)\}/.exec(body.slice(i));
        if (!args) return undefined;
        // A whole number followed by a numeric fraction may be a mixed number.
        if (/[0-9]/.test(args[1]) && /[0-9]/.test(args[2]) && /[0-9]\s*$/u.test(out)) return undefined;
        out += `(${args[1]}/${args[2]})`;
        i += args[0].length;
      } else if (command[1] === "xrightarrow") {
        // A flat label cannot contain another braced command, bounding recursion.
        const arg = /^\{([^{}]+)\}/.exec(body.slice(i));
        const label = arg && convertMath(arg[1]);
        if (!label) return undefined;
        out += `—[${label}]→`;
        i += arg[0].length;
      } else {
        if (!Object.hasOwn(COMMANDS, command[1])) return undefined;
        out += COMMANDS[command[1]];
      }
      continue;
    }
    if (c === "{" && body.startsWith("{,}", i) && i > 0
      && /[0-9]/.test(body[i - 1]) && /[0-9]/.test(body[i + 3] ?? "")) {
      out += ",";
      i += 3;
      continue;
    }
    if (c === "^" || c === "_") {
      if (!out.trim()) return undefined;
      const map = c === "^" ? SUPERSCRIPT : SUBSCRIPT;
      let group: string;
      if (body[i + 1] === "{") {
        const close = body.indexOf("}", i + 2);
        if (close < 0) return undefined;
        group = body.slice(i + 2, close);
        i = close + 1;
      } else {
        group = body[i + 1] ?? "";
        i += 2;
      }
      if (!group) return undefined;
      for (const g of group) {
        if (!Object.hasOwn(map, g)) return undefined;
        out += map[g];
      }
      continue;
    }
    if (/\p{L}/u.test(c)) {
      word.lastIndex = i;
      const name = word.exec(body)![0];
      if (Array.from(name).length > 2 && !mathWords.has(name)) return undefined;
      out += name;
      i += name.length;
      continue;
    }
    if (!plainMath.test(c)) return undefined;
    out += c;
    i += c.length;
  }
  out = out.trim().replace(/\s+/gu, " ");
  return out.replaceAll("⌊ ", "⌊").replaceAll(" ⌋", "⌋") || undefined;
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
