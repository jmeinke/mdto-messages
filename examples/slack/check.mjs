import assert from "node:assert/strict";
import { WebClient } from "@slack/web-api";
import { postMarkdown } from "./dist/send.js";

// Exercise the actual SDK's request serialization without contacting Slack.
const requests = [];
const slack = new WebClient("synthetic-example-token", {
  async fetch(url, init) {
    assert.equal(new URL(url).pathname, "/api/chat.postMessage");
    const form = new URLSearchParams(init.body);
    requests.push({
      channel: form.get("channel"),
      mrkdwn: form.get("mrkdwn"),
      text: form.get("text"),
      blocks: JSON.parse(form.get("blocks")),
    });
    return Response.json({ ok: true, ts: "1.0" });
  },
});
await postMarkdown(
  slack,
  "CEXAMPLE",
  "- Update\n\n" + "x".repeat(4000),
);
assert.deepEqual(
  requests.map(({ text }) => text),
  ["- Update\n\n" + "x".repeat(2990) + " (1/2)", "x".repeat(1010) + " (2/2)"],
);
assert.ok(requests.every(({ channel, mrkdwn }) => channel === "CEXAMPLE" && mrkdwn === "false"));
assert.deepEqual(
  requests.map(({ blocks }) => blocks[0].elements.map((element) => element.type)),
  [["rich_text_list", "rich_text_section"], ["rich_text_section"]],
);
