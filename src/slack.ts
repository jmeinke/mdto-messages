import { flatten, type Entity } from "./flatten.js";
import type { DocumentNode } from "./fragment.js";
interface SlackElement {
  type: "text" | "link";
  text: string;
  url?: string;
  style?: Record<string, true>;
}
interface Section {
  type: "rich_text_section";
  elements: SlackElement[];
}
interface List {
  type: "rich_text_list";
  style: "bullet" | "ordered";
  elements: Section[];
  indent?: number;
  offset?: number;
}
type Block =
  | Section
  | List
  | {
      type: "rich_text_preformatted" | "rich_text_quote";
      elements: SlackElement[];
    };
export interface SlackBody {
  blocks: {
    type: "rich_text";
    elements: Block[];
  }[];
}

export function slackElements(
  text: string,
  offset: number,
  entities: Entity[],
): SlackElement[] {
  const relevant = entities.filter(
    (e) => e.offset < offset + text.length && e.offset + e.length > offset,
  );
  const boundaries = new Set([0, text.length]);
  for (const e of relevant) {
    boundaries.add(Math.max(0, e.offset - offset));
    boundaries.add(Math.min(text.length, e.offset + e.length - offset));
  }
  const points = [...boundaries].sort((a, b) => a - b);
  return points.slice(0, -1).map((start, i) => {
    const element: SlackElement = {
      type: "text",
      text: text.slice(start, points[i + 1]),
    };
    const styles: Record<string, true> = {};
    for (const e of relevant) {
      if (e.offset > offset + start || e.offset + e.length <= offset + start)
        continue;
      if (e.type === "text_link") {
        element.type = "link";
        element.url = e.url;
      } else
        styles[
          e.type === "strikethrough"
            ? "strike"
            : e.type === "pre"
              ? "code"
              : e.type
        ] = true;
    }
    if (Object.keys(styles).length) element.style = styles;
    return element;
  });
}

const isList = (n: DocumentNode) => n.kind === "ol" || n.kind === "ul";
const inlineOrParagraph = (n: DocumentNode) =>
  ["text", "strong", "em", "a", "code", "del", "br", "p"].includes(n.kind);
function inline(n: DocumentNode) {
  const run = flatten(n);
  return slackElements(run.text, 0, run.entities);
}

/** Slack represents nested lists as adjacent elements at increasing indentation. */
function listBlocks(node: DocumentNode, indent: number): Block[] | undefined {
  if (indent > 8) return;
  const blocks: Block[] = [];
  let current: List | undefined;
  for (const [index, item] of node.children.entries()) {
    if (item.kind !== "li") return;
    const nestedAt = item.children.findIndex(isList);
    const content =
      nestedAt === -1 ? item.children : item.children.slice(0, nestedAt);
    const nested = nestedAt === -1 ? [] : item.children.slice(nestedAt);
    if (
      content.some((n) => !inlineOrParagraph(n)) ||
      nested.some((n) => !isList(n))
    )
      return;
    const elements = inline({ ...item, children: content });
    if (!elements.length) return;
    if (!current) {
      const ordered = node.kind === "ol";
      const offset = (node.start ?? 1) - 1 + index;
      if (ordered && offset < 0) return;
      current = {
        type: "rich_text_list",
        style: ordered ? "ordered" : "bullet",
        elements: [],
        ...(indent ? { indent } : {}),
        ...(ordered && offset ? { offset } : {}),
      };
      blocks.push(current);
    }
    current.elements.push({ type: "rich_text_section", elements });
    for (const sub of nested) {
      const child = listBlocks(sub, indent + 1);
      if (!child) return;
      blocks.push(...child);
      current = undefined;
    }
  }
  return blocks;
}

export function nativeSlack(root: DocumentNode): SlackBody | undefined {
  const elements: Block[] = [];
  let ordinary: DocumentNode[] = [];
  function flush() {
    if (ordinary.length) {
      const content = inline({ kind: "document", children: ordinary });
      if (content.length)
        elements.push({ type: "rich_text_section", elements: content });
      ordinary = [];
    }
  }
  for (const node of root.children) {
    if (node.kind === "p" || /^h[1-6]$/.test(node.kind)) {
      ordinary.push(node);
      continue;
    }
    flush();
    if (isList(node)) {
      const list = listBlocks(node, 0);
      if (!list) return;
      elements.push(...list);
    } else if (node.kind === "blockquote") {
      if (node.children.some((n) => n.kind !== "p")) return;
      const content = inline(node);
      if (!content.length) return;
      elements.push({ type: "rich_text_quote", elements: content });
    } else if (node.kind === "pre") {
      const text = flatten(node).text;
      if (!text) return;
      elements.push({
        type: "rich_text_preformatted",
        elements: [{ type: "text", text }],
      });
    } else {
      return;
    }
  }
  flush();
  return { blocks: [{ type: "rich_text", elements }] };
}
