import { decodeHTMLStrict } from "entities";
import { Tokenizer } from "marked";
// Match complete CommonMark references only. Decoding an entire HTML string
// would also apply the browser's legacy C1-to-Windows-1252 remapping.
export function decodeReferences(value: string): string {
  return value.replace(
    /&(?:#(\d{1,7})|#[xX]([a-fA-F0-9]{1,6})|[A-Za-z][A-Za-z0-9]{1,31});/g,
    (reference, decimal: string | undefined, hex: string | undefined) => {
      if (!decimal && !hex) return decodeHTMLStrict(reference);
      const code = decimal ? Number(decimal) : parseInt(hex!, 16);
      if (
        code > 0x10ffff ||
        (code >= 0xd800 && code <= 0xdfff) ||
        (code >= 0xfdd0 && code <= 0xfdef) ||
        (code & 0xffff) >= 0xfffe ||
        (code < 32 && ![9, 10, 13].includes(code)) ||
        (code >= 127 && code <= 159)
      )
        return "�";
      return String.fromCodePoint(code);
    },
  );
}

export class MarkdownTokenizer extends Tokenizer {
  // Bare addresses remain ordinary text in the common dialect.
  override url() {
    return undefined;
  }

  override inlineText(source: string) {
    const token = super.inlineText(source);
    if (token) token.text = token.raw;
    return token;
  }

  // Marked removes backslash escapes before exposing a link destination.
  // Retain the distinction between a literal ampersand and a character reference.
  private protectAmpersands(rawHref: string): string {
    return rawHref
      .trim()
      .replace(this.rules.other.hrefBrackets, "$1")
      .replace(this.rules.inline.anyPunctuation, (_, punctuation: string) =>
        punctuation === "&" ? "&amp;" : punctuation,
      );
  }

  override link(source: string) {
    const token = super.link(source);
    if (token?.raw.includes("\\&")) {
      const match = this.rules.inline.link.exec(token.raw);
      if (match) token.href = this.protectAmpersands(match[2]);
    }
    return token;
  }

  override def(source: string) {
    const token = super.def(source);
    if (token?.raw.includes("\\&")) {
      const match = this.rules.block.def.exec(token.raw);
      if (match) token.href = this.protectAmpersands(match[2]);
    }
    return token;
  }
}
