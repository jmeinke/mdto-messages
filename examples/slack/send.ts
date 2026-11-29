import type { RichTextBlock } from "@slack/types";
import type { WebClient } from "@slack/web-api";
import { toMessages } from "mdto-messages";

/** Send the returned bodies in order. Supply text fallbacks for notifications
 * and assistive technology, including a part number for longer replies. */
export async function postMarkdown(
  slack: WebClient,
  channel: string,
  markdown: string,
  summary: string,
): Promise<void> {
  const { messages } = toMessages(markdown, "slack");
  for (const [i, body] of messages.entries()) {
    const text =
      messages.length > 1
        ? `${summary} (${i + 1}/${messages.length})`
        : summary;
    const blocks: RichTextBlock[] = body.blocks;
    await slack.chat.postMessage({ channel, text, blocks });
  }
}
