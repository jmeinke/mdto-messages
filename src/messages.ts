import { flatten, type Entity } from "./flatten.js";
export type { Entity } from "./flatten.js";
import { nativeSlack, slackElements, type SlackBody } from "./slack.js";
export type { SlackBody } from "./slack.js";
import { normalizeLink } from "./links.js";
import {
  ConversionError,
  unknownTarget,
  describe,
  type Options,
  type Diagnostic,
  type DiagnosticCode,
} from "./api.js";
import { convert, parseDocument } from "./render.js";
import type { DocumentNode } from "./fragment.js";
export interface TelegramBody {
  text: string;
  entities: Entity[];
}
export interface DiscordBody {
  content: string;
  allowed_mentions: { parse: never[] };
}

const blankMessage = /^[\s\u0085]*$/u;

function discordText(text: string): string {
  const escape = (part: string) =>
    part.replace(/[\\`*_~|<>#\[\]()\-+.]/g, "\\$&");
  return text
    .split(/(https?:\/\/[^\s\u0085<>]+)/gi)
    .map((part, i) => {
      if (i % 2 === 0) return escape(part);
      // A plaintext link fallback encloses the URL in parentheses. Keep
      // parentheses that belong to the URL and escape the surrounding prose.
      let balance = 0;
      for (const character of part) {
        if (character === "(") balance++;
        else if (character === ")") balance--;
      }
      let end = part.length;
      while (balance < 0 && part[end - 1] === ")") {
        end--;
        balance++;
      }
      const url = normalizeLink(part.slice(0, end));
      if (!url) return escape(part);
      const rendered = /[*~|`\[\]]|__/.test(url) ? "<" + url + ">" : url;
      return rendered + escape(part.slice(end));
    })
    .join("");
}

/** Each chunk is bounded in UTF-16 units and ends at a Unicode scalar boundary. */
function chunks(
  text: string,
  limit: number,
): { start: number; text: string }[] {
  const result = [];
  let start = 0;
  while (start < text.length) {
    let end = Math.min(text.length, start + limit);
    if (end < text.length) {
      if (/[\uDC00-\uDFFF]/.test(text[end])) end--;
      const preferred = text.lastIndexOf("\n", end - 1);
      if (preferred >= start + limit / 2) end = preferred + 1;
    }
    result.push({ start, text: text.slice(start, end) });
    start = end;
  }
  return result;
}

export type SingleTarget =
  "whatsapp" | "threema" | "viber" | "teams" | "google-chat";
export type ApiTarget = "telegram" | "slack" | "discord" | SingleTarget;
export interface MessageBodies {
  telegram: TelegramBody;
  slack: SlackBody;
  discord: DiscordBody;
  whatsapp: {
    messaging_product: "whatsapp";
    type: "text";
    text: { body: string; preview_url: false };
  };
  threema: { text: string };
  viber: { type: "text"; text: string };
  teams: { body: { contentType: "html"; content: string } };
  "google-chat": { text: string; markupSyntax: "MARKUP_SYNTAX_CHAT" };
}
type SingleBody = MessageBodies[SingleTarget];
function singleMessage(
  input: string,
  target: SingleTarget,
  options: Options,
): MessageBatch<SingleBody> {
  const draft = convert(input, target, options);
  const strict = options.policy === "strict";
  const warnings: DiagnosticCode[] = draft.diagnostics.map((d) => d.code);
  if (blankMessage.test(draft.text)) {
    if (strict) throw new ConversionError("LOSS");
    return {
      messages: [],
      diagnostics: describe([...warnings, "EMPTY_MESSAGE"]),
    };
  }
  let text = draft.text;
  let body: SingleBody;
  const size = (s: string) => new TextEncoder().encode(s).length;
  switch (target) {
    case "whatsapp":
      if (text.length > 4096) throw new ConversionError("LIMIT");
      body = {
        messaging_product: "whatsapp",
        type: "text",
        text: { body: text, preview_url: false },
      };
      break;
    case "threema":
      if (size(text) > 3500) throw new ConversionError("LIMIT");
      body = { text };
      break;
    case "viber":
      if (text.length > 7000) throw new ConversionError("LIMIT");
      body = { type: "text", text };
      break;
    case "teams":
      body = { body: { contentType: "html", content: draft.html! } };
      if (size(JSON.stringify(body)) > 24000)
        throw new ConversionError("LIMIT");
      break;
    case "google-chat":
      if (text.includes("<")) {
        if (strict) throw new ConversionError("LOSS");
        warnings.push("MENTION_AS_TEXT");
        text = text.replaceAll("<", "‹");
      }
      body = { text, markupSyntax: "MARKUP_SYNTAX_CHAT" };
      if (size(JSON.stringify(body)) > 32000)
        throw new ConversionError("LIMIT");
      break;
  }
  return { messages: [body], diagnostics: describe(warnings) };
}
export interface MessageBatch<T> {
  messages: T[];
  diagnostics: Diagnostic[];
}
/** Build JSON-ready bodies for a receiving platform without sending a message. */
export function toMessages<T extends ApiTarget>(
  markdown: string,
  target: T,
  options?: Options,
): MessageBatch<MessageBodies[T]>;
export function toMessages(
  markdown: string,
  target: ApiTarget,
  options: Options = {},
): MessageBatch<SingleBody | TelegramBody | SlackBody | DiscordBody> {
  if (
    target === "whatsapp" ||
    target === "viber" ||
    target === "threema" ||
    target === "google-chat" ||
    target === "teams"
  )
    return singleMessage(markdown, target, options);
  if (!["telegram", "slack", "discord"].includes(target))
    throw unknownTarget(target, [
      "telegram",
      "slack",
      "discord",
      "whatsapp",
      "threema",
      "viber",
      "teams",
      "google-chat",
    ]);
  const doc = parseDocument(markdown, options);
  const warnings = new Set<DiagnosticCode>(doc.warnings);
  const has = (n: DocumentNode, kinds: string[]): boolean =>
    kinds.includes(n.kind) || n.children.some((c) => has(c, kinds));
  if (has(doc.root, ["table"])) warnings.add("TABLE_AS_ROWS");
  function losesBlockStructure(
    node: DocumentNode,
    withinList = false,
  ): boolean {
    const isList = node.kind === "ul" || node.kind === "ol";
    return (
      node.kind === "blockquote" ||
      (isList && withinList) ||
      node.children.some((child) =>
        losesBlockStructure(child, withinList || isList),
      )
    );
  }
  const run = flatten(doc.root);
  if (target === "slack" && has(doc.root, ["ul", "ol", "blockquote", "pre"])) {
    const native =
      run.text.length <= 3000 &&
      !blankMessage.test(run.text) &&
      nativeSlack(doc.root);
    if (native) {
      if (options.policy === "strict" && warnings.size)
        throw new ConversionError("LOSS");
      return { messages: [native], diagnostics: describe(warnings) };
    }
    warnings.add("FORMAT_AS_TEXT");
  } else if (losesBlockStructure(doc.root)) warnings.add("FORMAT_AS_TEXT");
  let { text, entities } = run;
  if (target === "discord") {
    if (entities.length) warnings.add("FORMAT_AS_TEXT");
    // Retain label and destination when the receiving field cannot carry entities.
    text = convert(markdown, "plaintext", {
      ...options,
      policy: options.policy === "compact" ? "compact" : "readable",
    }).text;
  }
  if (blankMessage.test(text)) warnings.add("EMPTY_MESSAGE");
  if (target === "telegram") {
    // Link destinations take precedence over code styling. Other decorations
    // give way to the remaining code/pre entities to satisfy Telegram's rules.
    const isCode = (e: Entity) => e.type === "code" || e.type === "pre";
    const overlap = (a: Entity, b: Entity) =>
      a.offset < b.offset + b.length && b.offset < a.offset + a.length;
    const links = entities.filter((e) => e.type === "text_link");
    const candidates = entities.filter(
      (e) => !isCode(e) || !links.some((link) => overlap(e, link)),
    );
    const code = candidates.filter(isCode);
    const retained = candidates.filter(
      (e) => isCode(e) || !code.some((c) => overlap(e, c)),
    );
    if (retained.length !== entities.length) warnings.add("ENTITY_SIMPLIFIED");
    entities = retained;
  }
  if (options.policy === "strict" && warnings.size)
    throw new ConversionError("LOSS");
  const messages: (TelegramBody | SlackBody | DiscordBody)[] = [];
  if (!blankMessage.test(text)) {
    // Reserve two UTF-16 units per input unit for Discord Markdown escaping.
    const limit = { telegram: 4096, slack: 3000, discord: 1000 }[target];
    for (const chunk of chunks(text, limit)) {
      if (target === "telegram") {
        const spans: Entity[] = [];
        for (const e of entities) {
          const start = Math.max(chunk.start, e.offset);
          const end = Math.min(
            chunk.start + chunk.text.length,
            e.offset + e.length,
          );
          if (end > start)
            spans.push({
              ...e,
              offset: start - chunk.start,
              length: end - start,
            });
        }
        if (spans.length > 100 || blankMessage.test(chunk.text))
          throw new ConversionError("LIMIT");
        messages.push({ text: chunk.text, entities: spans });
      } else if (target === "slack") {
        messages.push({
          blocks: [
            {
              type: "rich_text",
              elements: [
                {
                  type: "rich_text_section",
                  elements: slackElements(chunk.text, chunk.start, entities),
                },
              ],
            },
          ],
        });
      } else {
        const content = discordText(chunk.text);
        messages.push({ content, allowed_mentions: { parse: [] } });
      }
    }
  }
  return { messages, diagnostics: describe(warnings) };
}
