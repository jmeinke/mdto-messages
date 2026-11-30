import { displayLink, normalizeLink } from "./links.js";
import {
  Target,
  ConversionError,
  unknownTarget,
  describe,
  validate,
  type Options,
  type Policy,
  type Result,
  type DiagnosticCode,
} from "./api.js";
import {
  contains,
  markText,
  html,
  join,
  literal,
  wrap,
  type Fragment,
  type DocumentNode,
} from "./fragment.js";
import { MarkdownTokenizer, decodeReferences } from "./tokenizer.js";
import markedFootnote, {
  type Footnote,
  type FootnoteRef,
} from "marked-footnote";
import { Marked, type Token, type MarkedToken, type Tokens } from "marked";

export type Warning = Exclude<
  DiagnosticCode,
  "EMPTY_MESSAGE" | "ENTITY_SIMPLIFIED" | "MENTION_AS_TEXT"
>;
export interface Document {
  version: 1;
  root: DocumentNode;
  warnings: Warning[];
}
class Renderer {
  readonly warnings = new Set<Warning>();
  readonly rich: boolean;
  readonly mobileChat: boolean;
  readonly doubled: boolean;
  readonly markers: boolean;
  readonly bold: string;
  readonly compact: boolean;
  private nodes = 0;
  private workUnits = 0;
  constructor(
    readonly target: Target,
    readonly policy: Policy,
  ) {
    this.rich = ["html", "email", "teams", "slack"].includes(target);
    this.mobileChat = target === "whatsapp" || target === "google-chat";
    this.doubled = target === "discord" || target === "telegram";
    this.markers =
      this.doubled ||
      ["whatsapp", "threema", "viber", "google-chat"].includes(target);
    this.bold = this.doubled ? "**" : "*";
    this.compact = policy === "compact";
  }
  warn(code: Warning) {
    if (this.policy === "strict")
      throw new ConversionError("LOSS", `Strict policy prevents ${code}.`);
    this.warnings.add(code);
  }
  renderSiblings(tokens: Token[], depth: number): Fragment[] {
    const visible = tokens.filter(
      (t) => t.type !== "space" && t.type !== "def",
    );
    const isRawBlock = (t?: Token) => t?.type === "html" && t.block;
    return visible.map((token, i) => {
      const part = this.visit(token as MarkedToken | FootnoteRef, depth);
      if (
        this.target === "whatsapp" &&
        token.type === "em" &&
        /^\*[0-9]+\*$/.test(token.raw) &&
        /[0-9]$/.test(visible[i - 1]?.raw ?? "") &&
        /^[0-9]/.test(visible[i + 1]?.raw ?? "")
      ) {
        part.text = token.raw;
      }
      if (
        isRawBlock(token) &&
        (isRawBlock(visible[i - 1]) || isRawBlock(visible[i + 1]))
      )
        return wrap("p", part);
      return part;
    });
  }

  render(tokens: Token[], depth: number, block = false): Fragment {
    return join(
      this.renderSiblings(tokens, depth),
      block ? (this.compact ? "\n" : "\n\n") : "",
    );
  }

  visit(t: MarkedToken | FootnoteRef, depth: number): Fragment {
    const part = this.renderNode(t, depth);
    this.workUnits += part.text.length + part.htmlSize;
    if (this.workUnits > 4_194_304) throw new ConversionError("LIMIT");
    return part;
  }
  renderNode(t: MarkedToken | FootnoteRef, depth: number): Fragment {
    if (++this.nodes > 8192 || depth > 48) throw new ConversionError("LIMIT");
    const children = (tokens: Token[], block = false) =>
      this.render(tokens, depth + 1, block);
    switch (t.type) {
      case "footnoteRef":
        return literal("[" + t.id + "]");
      case "text":
      case "escape": {
        if (t.type === "text" && t.tokens) return children(t.tokens);
        const text = t.type === "escape" ? t.text : decodeReferences(t.text);
        if (this.markers && /[*_~`]/.test(text)) this.warn("AMBIGUOUS_MARKER");
        return literal(text);
      }
      case "checkbox":
        return literal(t.checked ? "☑ " : "☐ ");
      case "html":
        this.warn("RAW_HTML_LITERAL");
        return literal(t.block ? t.text.replace(/\n+$/, "") : t.text);
      case "br":
        return { ...wrap("br", literal("")), text: "\n" };
      case "hr":
        return { ...wrap("hr", literal("")), text: "—" };
      case "code":
      case "codespan": {
        const value = wrap("code", literal(t.text));
        const part = t.type === "code" ? wrap("pre", value) : value;
        if (!this.rich) {
          if (
            this.markers &&
            this.target !== "threema" &&
            !t.text.includes("`")
          ) {
            const fence =
              t.type === "code" || this.target === "viber" ? "```" : "`";
            part.text = fence + t.text + fence;
          } else this.warn("FORMAT_AS_TEXT");
        }
        return part;
      }
      case "em":
      case "del":
      case "strong": {
        if (!this.rich && !this.markers) this.warn("FORMAT_AS_TEXT");
        const value = wrap(t.type, children(t.tokens));
        if (this.markers) {
          const delimiter = {
            em: this.target === "telegram" ? "__" : "_",
            del: this.doubled ? "~~" : "~",
            strong: this.bold,
          }[t.type];
          markText(value, delimiter);
        }
        return value;
      }
      case "heading": {
        if (!this.rich) this.warn("FORMAT_AS_TEXT");
        const value = wrap("h" + t.depth, children(t.tokens));
        if (
          this.markers &&
          !(t.tokens.length === 1 && t.tokens[0].type === "strong")
        ) {
          markText(value, this.bold);
        }
        return value;
      }
      case "paragraph":
        return wrap("p", children(t.tokens));
      case "blockquote": {
        const value = wrap("blockquote", children(t.tokens, true));
        if (!this.rich) {
          if (
            ["whatsapp", "google-chat", "discord", "telegram"].includes(
              this.target,
            )
          )
            value.text = value.text
              .split("\n")
              .map((line) => "> " + line)
              .join("\n");
          else this.warn("FORMAT_AS_TEXT");
        }
        return value;
      }
      case "image":
      case "link": {
        const angleLink = t.type === "link" && t.autolink;
        let label = angleLink ? literal(t.text) : children(t.tokens);
        const authored = angleLink ? t.href : decodeReferences(t.href);
        const href = normalizeLink(authored);
        if (contains(label.nodes, "a")) {
          label = {
            ...literal(label.text),
            startsWithWebURL: label.startsWithWebURL,
            webTailLength: label.webTailLength,
          };
        }
        if (t.type === "image") this.warn("IMAGE_AS_LINK");
        if (!href) {
          this.warn("LINK_OMITTED");
          return label;
        }
        const display = displayLink(authored, href);
        if (!label.text || label.text === authored) label = literal(display);
        const result = wrap("a", label, { url: href });
        const web = this.mobileChat && /^https?:/i.test(href);
        if (web) {
          const host = /^https?:\/\/([^/:?#]+)/i.exec(display)![1];
          const asciiFold = (s: string) => s.replace(/[A-Z]/g, c => c.toLowerCase());
          const hostLabel =
            label.nodes.length === 1 &&
            label.nodes[0].kind === "text" &&
            asciiFold(label.text) === asciiFold(host);
          if (hostLabel || label.text === display) {
            result.text = display;
            result.startsWithWebURL = true;
          } else {
            result.text = label.text + (label.webTailLength ? " : " : ": ") + display;
          }
          result.webTailLength = display.length;
        } else {
          result.webTailLength = 0;
          if (label.text !== display) result.text = label.text + " (" + display + ")";
        }
        return result;
      }
      case "list": {
        const start = Number(t.start === "" ? 1 : t.start);
        const items = t.items.map((item, i) => {
          const value = this.visit(item, depth + 1);
          const prefix = t.ordered ? start + i + ". " : "- ";
          return { ...value, text: prefix + value.text.replace(/\n/g, "\n  ") };
        });
        const list = join(items, "\n");
        const tag = t.ordered ? "ol" : "ul";
        return wrap(tag, list, t.ordered ? { start } : {});
      }
      case "list_item":
        return this.listItem(t, depth);
      case "table":
        return this.table(t, depth);
      default:
        this.warn("UNSUPPORTED_LITERAL");
        return literal(t.raw);
    }
  }

  private listItem(t: Tokens.ListItem, depth: number): Fragment {
    const tokens = t.tokens.filter(
      (token) => token.type !== "space" && token.type !== "def",
    );
    const parts = this.renderSiblings(tokens, depth + 1).map((part, index) => {
      const token = tokens[index];
      if (
        index > 0 &&
        [
          "list",
          "blockquote",
          "code",
          "table",
          "paragraph",
          "heading",
          "hr",
          "html",
          "text",
        ].includes(token.type) &&
        tokens[index - 1].type !== "checkbox"
      )
        part.text =
          (["paragraph", "text"].includes(token.type) ? "\n\n" : "\n") +
          part.text;
      return part;
    });
    return wrap("li", join(parts));
  }
  private table(t: Tokens.Table, depth: number): Fragment {
    if (t.header.length > 32 || t.rows.length > 256)
      throw new ConversionError("LIMIT");
    if (!this.rich || this.target === "slack") this.warn("TABLE_AS_ROWS");
    const header = t.header.map((cell) => this.render(cell.tokens, depth + 1));
    const rows = t.rows.map((row) =>
      row.map((cell) => this.render(cell.tokens, depth + 1)),
    );
    const tr = (cells: Fragment[], tag: string) =>
      wrap("tr", join(cells.map((c) => wrap(tag, c))));
    const repeatedLabels =
      header.reduce((n, cell) => n + cell.text.length, 0) * rows.length;
    if (repeatedLabels > 262144) throw new ConversionError("LIMIT");
    const cards = rows.map((row) => {
      const fields = row.map((cell, i) => {
        const label = header[i]?.text || "Column " + (i + 1);
        const separator = header[i]?.webTailLength ? " : " : ": ";
        return label + separator + (this.mobileChat && !cell.text ? "—" : cell.text);
      });
      return this.mobileChat ? "- " + fields.join(" · ") : fields.join("\n");
    });
    const text = cards.length
      ? cards.join(this.mobileChat ? "\n" : "\n\n")
      : header.map((h) => h.text).join(" | ");
    if (this.target === "slack") {
      const lines = text.split("\n");
      const parts = lines.flatMap((line, i) =>
        i ? [wrap("br", literal("")), literal(line)] : [literal(line)],
      );
      return { ...wrap("p", join(parts)), text };
    }
    const table = wrap(
      "table",
      join([
        wrap("thead", tr(header, "th")),
        wrap("tbody", join(rows.map((r) => tr(r, "td")))),
      ]),
    );
    return { ...table, text };
  }
  document(markdown: string): Fragment {
    let value: Fragment;
    try {
      const parser = new Marked(markedFootnote());
      parser.setOptions({ tokenizer: new MarkdownTokenizer() });
      const tokens = parser.lexer(markdown, parser.defaults);
      const definitions = tokens.filter(
        (t): t is Footnote => t.type === "footnote",
      );
      const body = tokens.filter(
        (t) => t.type !== "footnote" && t.type !== "footnotes",
      );
      value = this.render(body, 0, true);
      const notes = definitions.sort(
        (a, b) =>
          Number(a.refs[0]?.id ?? Infinity) - Number(b.refs[0]?.id ?? Infinity),
      );
      let nextNumber =
        1 + Math.max(0, ...notes.map((note) => Number(note.refs[0]?.id ?? 0)));
      const sections: Fragment[] =
        value.text || value.nodes.length ? [value] : [];
      for (const note of notes) {
        const label = "[" + (note.refs[0]?.id ?? nextNumber++) + "] ";
        const content = this.render(note.content, 1, true);
        sections.push(wrap("div", join([literal(label), content])));
      }
      if (notes.length) value = join(sections, this.compact ? "\n" : "\n\n");
    } catch (error) {
      if (error instanceof ConversionError) throw error;
      throw new ConversionError(
        error instanceof RangeError ? "LIMIT" : "INVALID_INPUT",
      );
    }
    if (
      Math.max(value.text.length, value.htmlSize) >
      Math.min(262144, 1024 + markdown.length * 32)
    )
      throw new ConversionError("LIMIT");
    return value;
  }
}

export function convert(
  input: string,
  target: Target = "plaintext",
  options: Options = {},
): Result {
  if (!Object.values(Target).includes(target))
    throw unknownTarget(target, Object.values(Target));
  const markdown = validate(input, options);
  const renderer = new Renderer(target, options.policy ?? "readable");
  const value = renderer.document(markdown);
  return {
    target,
    text: value.text,
    ...(renderer.rich ? { html: html(value.nodes) } : {}),
    format: renderer.rich ? "html" : renderer.markers ? "markers" : "text",
    diagnostics: describe([...renderer.warnings].sort()),
  };
}
export function parseDocument(input: string, options: Options = {}): Document {
  const markdown = validate(input, options);
  const renderer = new Renderer("html", options.policy ?? "readable");
  const value = renderer.document(markdown);
  function normalize(node: DocumentNode): void {
    if (node.kind === "text") node.text = node.text!.replace(/\r\n?/g, "\n");
    else node.children.forEach(normalize);
  }
  value.nodes.forEach(normalize);
  return {
    version: 1,
    root: { kind: "document", children: value.nodes },
    warnings: [...renderer.warnings].sort(),
  };
}
