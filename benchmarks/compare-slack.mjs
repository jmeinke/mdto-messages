import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import { performance } from "node:perf_hooks";
import { toMessages } from "../dist/index.js";

// Install slackify-markdown@5.0.0 in a separate directory and pass its ESM entry.
const { slackifyMarkdown } = await import(pathToFileURL(resolve(process.argv[2])));
const workloads = JSON.parse(readFileSync(new URL("./workloads.json", import.meta.url)));
for (const { name, block, repeat } of workloads) {
  const source = block.repeat(repeat);
  for (const [engine, render] of [
    ["mdto-messages/block-kit", s => JSON.stringify(toMessages(s, "slack").messages)],
    ["slackify-markdown/mrkdwn", slackifyMarkdown],
  ]) {
    const times = [];
    let output;
    for (let i = 0; i < 6; i++) {
      const start = performance.now();
      output = render(source);
      if (i > 0) times.push(performance.now() - start);
    }
    times.sort((a, b) => a - b);
    console.log(JSON.stringify({ name, engine, inputBytes: Buffer.byteLength(source),
      outputBytes: Buffer.byteLength(output), medianMs: Number(times[2].toFixed(3)) }));
  }
}
