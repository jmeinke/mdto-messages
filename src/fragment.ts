export interface DocumentNode {
  kind: string;
  text?: string;
  url?: string;
  start?: number;
  /** A key into the fixed style table; never author-supplied CSS. */
  style?: StyleName;
  children: DocumentNode[];
}
// Inline styles for email tables. Only these constants can reach the output.
const styles = {
  table: "border-collapse:collapse",
  cell: "border:1px solid #d0d7de;padding:6px 10px",
  cellLeft: "border:1px solid #d0d7de;padding:6px 10px;text-align:left",
  cellCenter: "border:1px solid #d0d7de;padding:6px 10px;text-align:center",
  cellRight: "border:1px solid #d0d7de;padding:6px 10px;text-align:right",
} as const;
export type StyleName = keyof typeof styles;
export interface Fragment {
  text: string;
  nodes: DocumentNode[];
  htmlSize: number;
  startsWithWebURL?: boolean;
  // Length of the terminal URL and any attached sentence punctuation.
  webTailLength?: number;
}
const escape = (s: string) =>
  s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
function opening(n: DocumentNode) {
  const attr =
    n.kind === "a"
      ? ' href="' + escape(n.url!) + '"'
      : n.kind === "ol" && n.start !== 1
        ? ' start="' + n.start + '"'
        : "";
  const style =
    n.style && Object.hasOwn(styles, n.style)
      ? ' style="' + escape(styles[n.style]) + '"'
      : "";
  return "<" + n.kind + attr + style + ">";
}
const voidElement = (kind: string) => kind === "br" || kind === "hr";
export function html(nodes: DocumentNode[]): string {
  return nodes
    .map((n) =>
      n.kind === "text"
        ? escape(n.text!)
        : opening(n) +
          (voidElement(n.kind) ? "" : html(n.children) + "</" + n.kind + ">"),
    )
    .join("");
}
export function literal(text: string): Fragment {
  return {
    text,
    nodes: text ? [{ kind: "text", text, children: [] }] : [],
    htmlSize: escape(text).length,
  };
}
export function wrap(
  kind: string,
  part: Fragment,
  attributes: Pick<DocumentNode, "url" | "start" | "style"> = {},
): Fragment {
  const node = { kind, ...attributes, children: part.nodes };
  return {
    text: part.text,
    startsWithWebURL: part.startsWithWebURL,
    webTailLength: part.webTailLength,
    nodes: [node],
    htmlSize:
      part.htmlSize +
      opening(node).length +
      (voidElement(kind) ? 0 : kind.length + 3),
  };
}
const leadingPunctuation = /^[.,!?:;)\]}]*/;
const whitespace = /[\p{White_Space}\uFEFF]/u;
const leftDelimiter = /[\p{White_Space}\uFEFF(\[{]$/u;

export function markText(part: Fragment, delimiter: string): void {
  if (!part.webTailLength) {
    part.text = delimiter + part.text + delimiter;
    part.startsWithWebURL = false;
    return;
  }
  const prefix = part.text.slice(0, -part.webTailLength);
  const content = prefix.replace(/[\p{White_Space}\uFEFF]+$/u, "");
  if (content) {
    const gap = prefix.slice(content.length) || " ";
    part.text = delimiter + content + delimiter + gap + part.text.slice(prefix.length);
    part.startsWithWebURL = false;
  }
}

export function join(parts: Fragment[], sep = ""): Fragment {
  const nodes: DocumentNode[] = [];
  let htmlSize = 0;
  const text: string[] = [];
  let startsWithWebURL = false;
  let webTailLength = 0;
  // A punctuation-only sibling is terminal only if the following text permits it.
  const punctuationLengths: number[] = [];
  const canFollowURL: boolean[] = [];
  if (parts.some(part => part.webTailLength)) {
    let terminal = true;
    for (let i = parts.length - 1; i >= 0; i--) {
      const value = parts[i].text;
      const count = leadingPunctuation.exec(value)![0].length;
      if (count < value.length) terminal = whitespace.test(value[count]);
      else if (sep) terminal = true;
      punctuationLengths[i] = count;
      canFollowURL[i] = terminal;
    }
  }
  for (const [i, part] of parts.entries()) {
    if (i && sep) {
      text.push(sep);
      webTailLength = 0;
    }
    if (part.text) {
      const before = text[text.length - 1];
      if (!before) startsWithWebURL = !!part.startsWithWebURL;
      const gap = (webTailLength && !canFollowURL[i]) ||
        (before && part.startsWithWebURL && !leftDelimiter.test(before));
      if (gap) text.push(" ");
      text.push(part.text);
      if (webTailLength && !gap && punctuationLengths[i] === part.text.length) {
        webTailLength += part.text.length;
      } else {
        webTailLength = part.webTailLength ?? 0;
      }
    }
    htmlSize += part.htmlSize;
    for (const node of part.nodes) {
      const last = nodes[nodes.length - 1];
      if (node.kind === "text" && last?.kind === "text")
        nodes[nodes.length - 1] = { ...last, text: last.text! + node.text! };
      else nodes.push(node);
    }
  }
  return { text: text.join(""), startsWithWebURL, webTailLength, nodes, htmlSize };
}
export function contains(nodes: DocumentNode[], kind: string): boolean {
  return nodes.some((n) => n.kind === kind || contains(n.children, kind));
}
