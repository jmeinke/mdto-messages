import { ConversionError } from "./api.js";
import type { DocumentNode } from "./fragment.js";
type EntityType =
  | "bold"
  | "italic"
  | "strikethrough"
  | "code"
  | "pre"
  | "text_link";
export interface Entity {
  type: EntityType;
  offset: number;
  length: number;
  url?: string;
}
interface Run {
  text: string;
  entities: Entity[];
}
export function flatten(root: DocumentNode): Run {
  const pieces: string[] = [],
    entities: Entity[] = [];
  let length = 0;
  function add(text: string) {
    length += text.length;
    if (length > 262144) throw new ConversionError("LIMIT");
    pieces.push(text);
  }
  function visit(n: DocumentNode, inPre = false) {
    const start = length;
    if (n.kind === "text") {
      add(n.text!);
      return;
    }
    if (n.kind === "br" || n.kind === "hr") {
      add(n.kind === "br" ? "\n" : "—");
      return;
    }
    if (n.kind === "table") {
      const rows = n.children.flatMap((section) => section.children);
      const header = rows[0]?.children ?? [];
      const label = (cell: DocumentNode | undefined) =>
        cell ? flatten(cell).text : "";
      const labels = header.map(label);
      if (rows.length === 1) add(labels.join(" | "));
      rows.slice(1).forEach((row, i) => {
        if (i) add("\n\n");
        row.children.forEach((cell, j) => {
          if (j) add("\n");
          add((labels[j] || "Column " + (j + 1)) + ": ");
          visit(cell);
        });
      });
      return;
    }
    n.children.forEach((child, i) => {
      if (n.kind === "div" && i > 1) add("\n\n");
      if (n.kind === "ul" || n.kind === "ol") {
        if (i) add("\n");
        add(n.kind === "ul" ? "- " : (n.start ?? 1) + i + ". ");
      } else if (i && (n.kind === "document" || n.kind === "blockquote"))
        add("\n\n");
      else if (
        i &&
        n.kind === "li" &&
        ["ul", "ol", "p", "pre", "blockquote", "table", "hr"].includes(
          child.kind,
        )
      )
        add("\n");
      visit(child, inPre || n.kind === "pre");
    });
    const format: Record<string, EntityType> = {
      strong: "bold",
      em: "italic",
      del: "strikethrough",
      pre: "pre",
      code: "code",
      a: "text_link",
      h1: "bold",
      h2: "bold",
      h3: "bold",
      h4: "bold",
      h5: "bold",
      h6: "bold",
    };
    const kind = format[n.kind];
    if (kind && !inPre && length > start)
      entities.push({
        type: kind,
        offset: start,
        length: length - start,
        ...(n.url ? { url: n.url } : {}),
      });
  }
  visit(root);
  entities.sort((a, b) => a.offset - b.offset || b.length - a.length);
  const seen = new Set<string>();
  return {
    text: pieces.join(""),
    entities: entities.filter((e) => {
      const key = JSON.stringify(e);
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    }),
  };
}

/** The exclusive end of the next UTF-16 chunk. A full scalar must fit. */
export function chunkEnd(text: string, start: number, limit: number): number {
  if (limit <= 0) return start;
  let end = Math.min(text.length, start + limit);
  if (end < text.length) {
    if (/[\uDC00-\uDFFF]/.test(text[end])) end--;
    const preferred = text.lastIndexOf("\n", end - 1);
    if (preferred >= start + limit / 2) end = preferred + 1;
  }
  return end;
}

/** Each chunk is bounded in UTF-16 units and ends at a Unicode scalar boundary. */
export function chunks(
  text: string,
  limit: number,
): { start: number; text: string }[] {
  if (!Number.isSafeInteger(limit) || limit < 1)
    throw new RangeError("Chunk limit must be a positive safe integer.");
  const result = [];
  let start = 0;
  while (start < text.length) {
    const end = chunkEnd(text, start, limit);
    if (end <= start)
      throw new ConversionError("LIMIT", "The next character exceeds the chunk limit.");
    result.push({ start, text: text.slice(start, end) });
    start = end;
  }
  return result;
}
