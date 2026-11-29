import { readFileSync } from "node:fs";
import { performance } from "node:perf_hooks";
import { marked } from "marked";
import { convert } from "../dist/index.js";

const corpus = JSON.parse(
  readFileSync(new URL("./workloads.json", import.meta.url)),
);
for (const { name, block, repeat } of corpus) {
  const input = block.repeat(repeat);
  for (const [engine, render] of [
    ["library", (s) => convert(s, "email").html],
    ["marked-html", (s) => marked.parse(s)],
  ]) {
    const durations = [];
    let result;
    for (let i = 0; i < 1020; i++) {
      const start = performance.now();
      result = render(input);
      if (i >= 20) durations.push(performance.now() - start);
    }
    durations.sort((a, b) => a - b);
    console.log(
      JSON.stringify({
        name,
        engine,
        inputBytes: Buffer.byteLength(input),
        outputBytes: Buffer.byteLength(result),
        samples: durations.length,
        medianMs: +((durations[499] + durations[500]) / 2).toFixed(3),
      }),
    );
  }
}
