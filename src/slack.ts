import { chunkEnd, flatten, type Entity } from "./flatten.js";
import type { DocumentNode } from "./fragment.js";
type SlackElement = ({ type: "text" } | { type: "link"; url: string }) & {
  text: string;
  style?: Record<string, true>;
};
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
  text: string;
  mrkdwn: false;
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
    let url: string | undefined;
    const styles: Record<string, true> = {};
    for (const e of relevant) {
      if (e.offset > offset + start || e.offset + e.length <= offset + start)
        continue;
      if (e.type === "text_link") {
        url = e.url;
      } else
        styles[
          e.type === "strikethrough"
            ? "strike"
            : e.type === "pre"
              ? "code"
              : e.type
        ] = true;
    }
    const value = text.slice(start, points[i + 1]);
    const element: SlackElement = url
      ? { type: "link", text: value, url }
      : { type: "text", text: value };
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

const SLACK_LIMIT = 3000;
// Leave room under Slack’s recommended 4,000 characters for multipart labels.
const FALLBACK_LIMIT = 3900;
const fallbackEscapes: Record<string, string | undefined> = {
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
};
function fallbackText(text: string): string {
  let encoded = "";
  for (const scalar of text) {
    const escaped = fallbackEscapes[scalar] ?? scalar;
    if (encoded.length + escaped.length > FALLBACK_LIMIT) return encoded + "…";
    encoded += escaped;
  }
  return encoded;
}

type Run = ReturnType<typeof flatten>;

function hasNativeStructure(node: DocumentNode): boolean {
  return (
    isList(node) ||
    node.kind === "pre" ||
    node.kind === "blockquote" ||
    node.children.some(hasNativeStructure)
  );
}

/** A preformatted element carries its own code style. Other elements clip
 * inline links and styles to the same scalar boundaries as their text. */
function section(
  run: Run,
  type: "rich_text_section" | "rich_text_quote" | "rich_text_preformatted",
  start = 0,
  text = run.text,
): Block {
  return {
    type,
    elements:
      type === "rich_text_preformatted"
        ? [{ type: "text", text }]
        : slackElements(text, start, run.entities),
  };
}

export function renderSlack(root: DocumentNode): {
  messages: SlackBody[];
  simplified: boolean;
} {
  const messages: SlackBody[] = [];
  let elements: Block[] = [];
  let fallback = "";
  let simplified = false;
  function flush() {
    if (elements.length) {
      messages.push({
        text: fallbackText(fallback),
        mrkdwn: false,
        blocks: [{ type: "rich_text", elements }],
      });
    }
    elements = [];
    fallback = "";
  }

  function available(): number {
    return SLACK_LIMIT - fallback.length - (elements.length ? 2 : 0);
  }

  function append(blocks: Block[], text: string) {
    if (text.length > available()) flush();
    fallback += (elements.length ? "\n\n" : "") + text;
    elements.push(...blocks);
  }

  function addBlock(node: DocumentNode, run: Run) {
    let type:
      | "rich_text_section"
      | "rich_text_quote"
      | "rich_text_preformatted" = "rich_text_section";
    if (isList(node)) {
      const blocks = run.text.length <= SLACK_LIMIT && listBlocks(node, 0);
      if (blocks && blocks.length) {
        append(blocks, run.text);
        return;
      }
      simplified = true;
    } else if (node.kind === "blockquote") {
      if (run.text.length && node.children.every((n) => n.kind === "p"))
        type = "rich_text_quote";
      else simplified = true;
    } else if (node.kind === "pre") {
      if (run.text.length) type = "rich_text_preformatted";
      else simplified = true;
    } else if (
      node.kind === "hr" ||
      (node.kind === "div" && hasNativeStructure(node))
    ) {
      simplified = true;
    }
    if (!run.text.length) return;
    if (run.text.length <= SLACK_LIMIT) {
      append([section(run, type)], run.text);
      return;
    }
    let start = 0;
    while (start < run.text.length) {
      const end = chunkEnd(run.text, start, available());
      if (end > start) {
        const text = run.text.slice(start, end);
        append([section(run, type, start, text)], text);
        start = end;
      }
      if (start < run.text.length) flush();
    }
  }

  // Keep whole list items together and preserve their original numbering.
  function longList(node: DocumentNode) {
    const slice = (from: number, to: number): DocumentNode => ({
      ...node,
      start: (node.start ?? 1) + from,
      children: node.children.slice(from, to),
    });
    let start = 0,
      length = 0;
    function emit(end: number) {
      const part = slice(start, end);
      addBlock(part, flatten(part));
      start = end;
      length = 0;
    }
    for (let i = 0; i < node.children.length; i++) {
      const itemLength = flatten(slice(i, i + 1)).text.length;
      if (i > start && length + 1 + itemLength > available()) emit(i);
      if (i === start && itemLength <= SLACK_LIMIT && itemLength > available())
        flush();
      length += (i > start ? 1 : 0) + itemLength;
      if (itemLength > SLACK_LIMIT) emit(i + 1);
    }
    if (start < node.children.length) emit(node.children.length);
  }

  for (const node of root.children) {
    const run = flatten(node);
    if (isList(node) && run.text.length > SLACK_LIMIT) longList(node);
    else addBlock(node, run);
  }
  flush();
  if (messages.length > 1) {
    for (const [index, body] of messages.entries())
      body.text += ` (${index + 1}/${messages.length})`;
  }
  return { messages, simplified };
}
