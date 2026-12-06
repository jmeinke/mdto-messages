import { diagnostics } from "./diagnostics.js";

/** Composer destinations accepted by convert. API payloads use the smaller ApiTarget set. */
export const Target = {
  Plaintext: "plaintext",
  HTML: "html",
  Email: "email",
  WhatsApp: "whatsapp",
  Threema: "threema",
  Signal: "signal",
  Viber: "viber",
  GoogleChat: "google-chat",
  Discord: "discord",
  Telegram: "telegram",
  Teams: "teams",
  Slack: "slack",
} as const;
export type Target = (typeof Target)[keyof typeof Target];
export type Policy = "readable" | "compact" | "strict";
export type TableMode = "auto" | "cards" | "code";
export interface Options {
  /** Default: readable. Compact reduces spacing; strict rejects detected formatting losses. */
  policy?: Policy;
  /** Input budget in UTF-16 code units. Defaults to 32,768; maximum 131,072. */
  maxInputLength?: number;
  /**
   * Opt-in readability pass for AI-generated drafts (math, citations, code
   * fences, tracking parameters, quotes and lists). Supported by `convert`
   * only; `toMessages` rejects `true` with INVALID_INPUT. Default `false`.
   */
  aiDraft?: boolean;
  /**
   * Table rendering: `auto` (native destination, default), `cards` (labeled
   * fields) or `code` (pipe-separated columns in a code block). Supported by
   * `convert` only; `toMessages` rejects values other than `auto`.
   */
  tableMode?: TableMode;
}
const optionKeys = ["policy", "maxInputLength", "aiDraft", "tableMode"];
const tableModes: readonly string[] = ["auto", "cards", "code"];
export type DiagnosticCode = keyof typeof diagnostics;
export interface Diagnostic {
  code: DiagnosticCode;
  severity: "warning";
  action: string;
}
export function describe(codes: Iterable<DiagnosticCode>): Diagnostic[] {
  return Array.from(codes, (code) => ({ code, ...diagnostics[code] }));
}
export type ErrorCode = "INVALID_INPUT" | "LIMIT" | "UNKNOWN_TARGET" | "LOSS";
const errors: Record<ErrorCode, string> = {
  INVALID_INPUT: "Expected valid Markdown text and conversion options.",
  LIMIT: "Conversion exceeded a document, output or platform limit.",
  UNKNOWN_TARGET: "Unsupported destination for this operation.",
  LOSS: "Strict policy prevents a conversion that would lose formatting or content.",
};
/** Conversion failed. Branch on code rather than parsing the error message. */
export class ConversionError extends Error {
  constructor(
    readonly code: ErrorCode,
    detail = errors[code],
  ) {
    super(detail);
    this.name = "ConversionError";
  }
}
export function unknownTarget(
  target: unknown,
  valid: readonly string[],
): ConversionError {
  const name =
    typeof target === "string" && /^[a-z0-9_-]{1,40}$/i.test(target)
      ? ' "' + target + '"'
      : "";
  return new ConversionError(
    "UNKNOWN_TARGET",
    "Unknown target" + name + ". Expected one of: " + valid.join(", ") + ".",
  );
}
export interface Result {
  target: Target;
  /** Text to paste, or the plain-text clipboard alternative for a rich destination. */
  text: string;
  /** Escaped HTML fragment for rich destinations. */
  html?: string;
  format: "html" | "text" | "markers";
  diagnostics: Diagnostic[];
  /** Present only when `aiDraft` or a non-`auto` `tableMode` was requested. */
  hasTable?: boolean;
}
export function validate(markdown: string, options: Options): string {
  if (typeof markdown !== "string" || !options || typeof options !== "object")
    throw new ConversionError("INVALID_INPUT");
  if (
    Array.isArray(options) ||
    Object.keys(options).some((key) => !optionKeys.includes(key))
  )
    throw new ConversionError(
      "INVALID_INPUT",
      "Supported conversion options are policy, maxInputLength, aiDraft and tableMode.",
    );
  if (options.aiDraft !== undefined && typeof options.aiDraft !== "boolean")
    throw new ConversionError("INVALID_INPUT", "aiDraft must be a boolean.");
  if (
    options.tableMode !== undefined &&
    !tableModes.includes(options.tableMode as string)
  )
    throw new ConversionError(
      "INVALID_INPUT",
      "tableMode must be auto, cards or code.",
    );
  const limit =
    options.maxInputLength === undefined ? 32768 : options.maxInputLength;
  if (!Number.isInteger(limit) || limit < 1 || limit > 131072)
    throw new ConversionError(
      "INVALID_INPUT",
      "maxInputLength must be an integer from 1 through 131072 UTF-16 units.",
    );
  if (markdown.length > limit)
    throw new ConversionError(
      "LIMIT",
      `Input contains ${markdown.length} UTF-16 units; maximum is ${limit}.`,
    );
  if (
    /[\u0000-\u0008\u000b\u000c\u000e-\u001f\uD800-\uDFFF\uFFFE\uFFFF]/u.test(
      markdown,
    )
  )
    throw new ConversionError(
      "INVALID_INPUT",
      "Input contains a forbidden control character or unpaired surrogate.",
    );
  if (
    options.policy !== undefined &&
    !["readable", "compact", "strict"].includes(options.policy)
  )
    throw new ConversionError(
      "INVALID_INPUT",
      "policy must be readable, compact or strict.",
    );
  return markdown.replace(/^\uFEFF/, "");
}
/** Body APIs build platform payloads from the default rendering only. */
export function rejectDraftOptions(options: unknown): void {
  if (!options || typeof options !== "object") return;
  const { aiDraft, tableMode } = options as Options;
  if (aiDraft === true || (tableMode !== undefined && tableMode !== "auto"))
    throw new ConversionError(
      "INVALID_INPUT",
      "aiDraft and tableMode are supported by convert only, not by toMessages.",
    );
}
