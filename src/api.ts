import { diagnostics } from "./diagnostics.js";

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
export interface Options {
  policy?: Policy;
  maxInputLength?: number;
}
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
  text: string;
  html?: string;
  format: "html" | "text" | "markers";
  diagnostics: Diagnostic[];
}
export function validate(markdown: string, options: Options): string {
  if (typeof markdown !== "string" || !options || typeof options !== "object")
    throw new ConversionError("INVALID_INPUT");
  if (
    Array.isArray(options) ||
    Object.keys(options).some(
      (key) => key !== "policy" && key !== "maxInputLength",
    )
  )
    throw new ConversionError(
      "INVALID_INPUT",
      "Supported conversion options are policy and maxInputLength.",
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
