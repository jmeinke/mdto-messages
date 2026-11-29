export interface DocumentNode {
  kind: string;
  text?: string;
  url?: string;
  start?: number;
  children: DocumentNode[];
}
export interface Fragment {
  text: string;
  nodes: DocumentNode[];
  htmlSize: number;
  endsInWebLink?: boolean;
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
  return "<" + n.kind + attr + ">";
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
  attributes: Pick<DocumentNode, "url" | "start"> = {},
): Fragment {
  const node = { kind, ...attributes, children: part.nodes };
  return {
    text: part.text,
    endsInWebLink: part.endsInWebLink,
    nodes: [node],
    htmlSize:
      part.htmlSize +
      opening(node).length +
      (voidElement(kind) ? 0 : kind.length + 3),
  };
}
export function linkBoundary(endsInWebLink: boolean | undefined, next: string): string {
  return endsInWebLink && /^[^\p{White_Space}\uFEFF]/u.test(next) ? " " : "";
}

export function join(parts: Fragment[], sep = ""): Fragment {
  const nodes: DocumentNode[] = [];
  let htmlSize = 0;
  const text: string[] = [];
  let endsInWebLink = false;
  for (const [i, part] of parts.entries()) {
    if (i && sep) {
      text.push(linkBoundary(endsInWebLink, sep), sep);
      endsInWebLink = false;
    }
    if (part.text) {
      text.push(linkBoundary(endsInWebLink, part.text), part.text);
      endsInWebLink = !!part.endsInWebLink;
    }
    htmlSize += part.htmlSize;
    for (const node of part.nodes) {
      const last = nodes[nodes.length - 1];
      if (node.kind === "text" && last?.kind === "text")
        nodes[nodes.length - 1] = { ...last, text: last.text! + node.text! };
      else nodes.push(node);
    }
  }
  return { text: text.join(""), endsInWebLink, nodes, htmlSize };
}
export function contains(nodes: DocumentNode[], kind: string): boolean {
  return nodes.some((n) => n.kind === kind || contains(n.children, kind));
}
