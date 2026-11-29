import type { RichTextBlock } from "@slack/types";
import type { WebClient } from "@slack/web-api";
import { toMessages } from "mdto-messages";

/** Each body includes a notification and screen-reader fallback for its own part. */
export async function postMarkdown(
  slack: WebClient,
  channel: string,
  markdown: string,
): Promise<void> {
  const { messages } = toMessages(markdown, "slack");
  for (const { text, mrkdwn, blocks } of messages) {
    const richBlocks: RichTextBlock[] = blocks;
    await slack.chat.postMessage({ channel, text, mrkdwn, blocks: richBlocks });
  }
}
