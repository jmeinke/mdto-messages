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
  type TableMode,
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
  type StyleName,
} from "./fragment.js";
import {
  calloutLabel,
  convertMath,
  draftExtensions,
  legacyCitations,
  listNumber,
  stripTracking,
  tableWidth,
} from "./draft.js";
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
  markers: boolean;
  readonly bold: string;
  readonly compact: boolean;
  private nodes = 0;
  private workUnits = 0;
  /** Set when the parsed document contains a real Markdown table. */
  sawTable = false;
  constructor(
    readonly target: Target,
    readonly policy: Policy,
    readonly draft = false,
    readonly tableMode: TableMode = "auto",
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
    const numericInfix = (token: Token, i: number) =>
      token.type === "em" &&
      /^\*[0-9]+\*$/.test(token.raw) &&
      /[0-9]$/.test(visible[i - 1]?.raw ?? "") &&
      /^[0-9]/.test(visible[i + 1]?.raw ?? "");
    const parts = visible.map((token, i) => {
      // A product such as 2*3*4 is arithmetic, not emphasis.
      if (this.draft && numericInfix(token, i)) {
        if (this.markers && this.target !== "whatsapp")
          this.warn("AMBIGUOUS_MARKER");
        return literal(token.raw);
      }
      const part = this.visit(token as MarkedToken | FootnoteRef, depth);
      if (this.target === "whatsapp" && numericInfix(token, i)) {
        part.text = token.raw;
      }
      if (
        isRawBlock(token) &&
        (isRawBlock(visible[i - 1]) || isRawBlock(visible[i + 1]))
      )
        return wrap("p", part);
      return part;
    });
    if (this.draft && !this.rich && !this.mobileChat)
      this.flattenLinkParentheses(visible, parts);
    return parts;
  }

  /** "([label](url))" reads as "label (url)" in plain text. Parentheses that
   * also enclose other words are real grouping and remain. */
  private flattenLinkParentheses(tokens: Token[], parts: Fragment[]) {
    for (let i = 1; i + 1 < tokens.length; i++) {
      if (tokens[i].type !== "link") continue;
      if (tokens[i - 1].type !== "text" || tokens[i + 1].type !== "text")
        continue;
      const before = parts[i - 1].text;
      const after = parts[i + 1].text;
      if (!/(?:^|\s)\($/u.test(before) || !after.startsWith(")")) continue;
      if (!/ \([^\s()]+\)$/.test(parts[i].text)) continue;
      parts[i - 1] = { ...parts[i - 1], text: before.slice(0, -1) };
      parts[i + 1] = { ...parts[i + 1], text: after.slice(1) };
    }
  }

  /** Native chat code for a draft. A source that contains a triple fence
   * cannot be fenced safely, so it stays literal (indented for blocks). */
  private draftCode(block: boolean, text: string): string {
    if (!text.includes("```")) {
      if (block) return "```\n" + text + "\n```";
      if (!text.includes("`")) {
        const fence = this.target === "viber" ? "```" : "`";
        return fence + text + fence;
      }
      if (!text.startsWith("`") && !text.endsWith("`"))
        return "```" + text + "```";
    }
    this.warn("FORMAT_AS_TEXT");
    return block
      ? text
          .split("\n")
          .map((line) => "    " + line)
          .join("\n")
      : text;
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
    const custom = t as unknown as Tokens.Generic;
    if (custom.type === "draftMath") {
      const text = convertMath(custom.text as string) ?? custom.raw;
      if (this.markers && /[*_~`]/.test(text)) this.warn("AMBIGUOUS_MARKER");
      return literal(text);
    }
    if (custom.type === "draftUrl") return this.bareUrl(custom.raw);
    switch (t.type) {
      case "footnoteRef":
        return literal("[" + t.id + "]");
      case "text":
      case "escape": {
        if (t.type === "text" && t.tokens) return children(t.tokens);
        let text = t.type === "escape" ? t.text : decodeReferences(t.text);
        if (this.draft && t.type === "text") text = legacyCitations(text);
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
          if (this.draft && this.markers && this.target !== "threema") {
            part.text = this.draftCode(t.type === "code", t.text);
          } else if (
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
          !(t.tokens.length === 1 && t.tokens[0].type === "strong") &&
          // Nested bold markers would cancel out in chat composers.
          !(this.draft && contains(value.nodes, "strong"))
        ) {
          markText(value, this.bold);
        }
        return value;
      }
      case "paragraph":
        return wrap("p", children(t.tokens));
      case "blockquote": {
        let value = wrap("blockquote", children(t.tokens, true));
        if (this.draft) value = this.callout(value, t.tokens);
        if (!this.rich) {
          const quotes = [
            "whatsapp",
            "google-chat",
            "discord",
            "telegram",
          ].includes(this.target);
          // Drafts keep each nesting level visible as a "> " prefix.
          if (quotes || this.draft)
            value.text = value.text
              .split("\n")
              .map((line) => "> " + line)
              .join("\n");
          if (!quotes) this.warn("FORMAT_AS_TEXT");
        }
        return value;
      }
      case "image":
      case "link": {
        const angleLink = t.type === "link" && t.autolink;
        let label = angleLink ? literal(t.text) : children(t.tokens);
        const original = angleLink ? t.href : decodeReferences(t.href);
        const authored =
          this.draft && t.type === "link" ? stripTracking(original) : original;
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
        if (!label.text || label.text === authored || label.text === original)
          label = literal(display);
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
          // Drafts keep authored numbers, such as 1. followed by 10.
          const number = this.draft
            ? (listNumber(item.raw) ?? start + i)
            : start + i;
          const task = !this.rich && this.draft && item.task;
          const prefix = t.ordered ? number + ". " : task ? "" : "- ";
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
  private callout(value: Fragment, tokens: Token[]): Fragment {
    const first = tokens.find((token) => token.type !== "space");
    if (first?.type !== "paragraph") return value;
    const label = calloutLabel(first.raw);
    if (!label) return value;
    const marker = /^\[![A-Za-z]+\][ \t]*(?:\r?\n)*/;
    const replace = (text: string, hasInlineSibling = false) =>
      text.replace(marker, (found) =>
        hasInlineSibling || found.length < text.length ? label + ": " : label + ":",
      );
    const quote = value.nodes[0];
    const paragraph = quote?.children[0];
    const node = paragraph?.kind === "p" ? paragraph.children[0] : undefined;
    if (node?.kind === "text" && marker.test(node.text!)) {
      const children = [{ ...node, text: replace(node.text!, paragraph!.children.length > 1) }];
      quote.children = [
        { ...paragraph!, children: [...children, ...paragraph!.children.slice(1)] },
        ...quote.children.slice(1),
      ];
    }
    return { ...value, text: replace(value.text) };
  }

  private bareUrl(raw: string): Fragment {
    const cleaned = this.draft ? stripTracking(raw) : raw;
    const href = normalizeLink(cleaned);
    if (href && this.target === "email") {
      const display = displayLink(cleaned, href);
      return { ...wrap("a", literal(display), { url: href }), webTailLength: 0 };
    }
    if (this.markers && /[*_~`]/.test(cleaned)) this.warn("AMBIGUOUS_MARKER");
    return literal(cleaned);
  }

  /** A pipe-separated table inside the destination's code block. */
  private codeTable(lines: string): Fragment {
    const value = wrap("pre", wrap("code", literal(lines)));
    if (!this.rich) {
      if (this.markers && this.target !== "threema")
        value.text = this.draftCode(true, lines);
      else this.warn("FORMAT_AS_TEXT");
    }
    return value;
  }

  private table(t: Tokens.Table, depth: number): Fragment {
    if (t.header.length > 32 || t.rows.length > 256)
      throw new ConversionError("LIMIT");
    const mode = this.tableMode;
    const enhanced = this.draft || mode !== "auto";
    if (enhanced) {
      const lines = t.raw.replace(/\n+$/, "").split("\n");
      if (lines.slice(2).some((line) => tableWidth(line) !== t.header.length)) {
        const parts = lines.flatMap((line, i) => [
          ...(i ? [{ ...wrap("br", literal("")), text: "\n" }] : []),
          literal(line),
        ]);
        if (this.markers && /[*_~`]/.test(t.raw)) this.warn("AMBIGUOUS_MARKER");
        return wrap("p", join(parts));
      }
    }
    this.sawTable = true;
    const native = mode === "auto" && this.rich && this.target !== "slack";
    if (!native) this.warn("TABLE_AS_ROWS");
    const markers = this.markers;
    if (mode === "code") this.markers = false;
    const renderRow = (cells: Tokens.TableCell[]) =>
      cells.map((cell) => this.render(cell.tokens, depth + 1));
    const header = renderRow(t.header);
    const rows = t.rows.map(renderRow);
    this.markers = markers;
    const repeatedLabels =
      header.reduce((n, cell) => n + cell.text.length, 0) *
      (enhanced ? Math.max(rows.length, 1) : rows.length);
    if (repeatedLabels > 262144) throw new ConversionError("LIMIT");
    const dash = this.mobileChat || enhanced;
    const value = (cell: Fragment) => (dash && !cell.text ? "—" : cell.text);
    if (mode === "code") {
      const codeCell = (cell: Fragment) =>
        value(cell).replace(/[\\|]/g, "\\$&").replace(/\r?\n/g, " ");
      const lines = [header, ...rows]
        .map((row) => row.map(codeCell).join(" | "))
        .join("\n");
      return this.codeTable(lines);
    }
    const label = (i: number) => header[i]?.text || "Column " + (i + 1);
    const separator = (i: number) => (header[i]?.webTailLength ? " : " : ": ");
    // A header-only table still reads as one labeled row in drafts.
    const fieldRows =
      rows.length || !enhanced ? rows : [header.map(() => literal(""))];
    const stacked = enhanced && !this.rich;
    const headerName = header[0]?.nodes;
    const namedRows = stacked && header.length > 1 && headerName.length === 1 &&
      headerName[0].kind === "text" && /^[\p{L} ]+$/u.test(headerName[0].text!);
    const cards = fieldRows.map((row) => {
      const fields = row.map((cell, i) => label(i) + separator(i) + value(cell));
      if (stacked) {
        const first = row[0];
        const strong = first.nodes[0];
        const name = strong?.children[0];
        // Promote a fully bold row name only under a plain heading with no units or links.
        if (namedRows && first.nodes.length === 1 && strong.kind === "strong" &&
            strong.children.length === 1 && name.kind === "text" && /\p{L}/u.test(name.text!)) {
          fields[0] = first.text;
        }
        return fields.join("\n");
      }
      return this.mobileChat ? "- " + fields.join(" · ") : fields.join("\n");
    });
    const text = cards.length
      ? cards.join(this.mobileChat && !stacked ? "\n" : "\n\n")
      : header.map((h) => h.text).join(" | ");
    if (mode === "cards" && this.rich) {
      const blocks = fieldRows.map((row) =>
        wrap(
          "p",
          join(
            row.flatMap((cell, i) => [
              ...(i ? [wrap("br", literal(""))] : []),
              literal(label(i) + separator(i)),
              cell.text ? cell : literal("—"),
            ]),
          ),
        ),
      );
      return { ...join(blocks), text };
    }
    if (this.target === "slack") {
      const lines = text.split("\n");
      const parts = lines.flatMap((line, i) =>
        i ? [wrap("br", literal("")), literal(line)] : [literal(line)],
      );
      return { ...wrap("p", join(parts)), text };
    }
    // Email clients ignore stylesheets; drafts carry fixed inline styles and
    // take alignment from the parsed delimiter row only.
    const styled = this.draft && this.target === "email";
    const alignStyle: Record<string, StyleName> = {
      left: "cellLeft",
      center: "cellCenter",
      right: "cellRight",
    };
    const cellStyle = (i: number): StyleName =>
      alignStyle[t.align[i] ?? ""] ?? "cellLeft";
    const tr = (cells: Fragment[], tag: string) =>
      wrap(
        "tr",
        join(
          cells.map((c, i) =>
            wrap(tag, c, styled ? { style: cellStyle(i) } : {}),
          ),
        ),
      );
    const table = wrap(
      "table",
      join([
        wrap("thead", tr(header, "th")),
        wrap("tbody", join(rows.map((r) => tr(r, "td")))),
      ]),
      styled ? { style: "table" } : {},
    );
    return { ...table, text };
  }
  document(markdown: string): Fragment {
    let value: Fragment;
    try {
      const parser = this.draft
        ? new Marked(markedFootnote(), { extensions: draftExtensions })
        : new Marked(markedFootnote());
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
        const section = join([literal(label), content]);
        const [first, ...rest] = content.nodes;
        // Email drafts keep the label beside the opening line in mail clients.
        if (this.draft && this.target === "email" && first?.kind === "p") {
          const labelNode = { kind: "text", text: label, children: [] };
          section.nodes = [
            { ...first, children: [labelNode, ...first.children] },
            ...rest,
          ];
        }
        sections.push(wrap("div", section));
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

/**
 * Render one Markdown document for a composer. Defaults to plain text.
 * Use the returned text for ordinary paste and html when the destination accepts rich paste.
 * @throws ConversionError for invalid input, unsupported targets, limits or a strict-policy loss.
 */
export function convert(
  input: string,
  target: Target = "plaintext",
  options: Options = {},
): Result {
  if (!Object.values(Target).includes(target))
    throw unknownTarget(target, Object.values(Target));
  const markdown = validate(input, options);
  const tableMode = options.tableMode ?? "auto";
  const optedIn = options.aiDraft === true || tableMode !== "auto";
  const renderer = new Renderer(
    target,
    options.policy ?? "readable",
    options.aiDraft === true,
    tableMode,
  );
  const value = renderer.document(markdown);
  return {
    target,
    text: value.text,
    ...(renderer.rich ? { html: html(value.nodes) } : {}),
    format: renderer.rich ? "html" : renderer.markers ? "markers" : "text",
    diagnostics: describe([...renderer.warnings].sort()),
    ...(optedIn ? { hasTable: renderer.sawTable } : {}),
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
