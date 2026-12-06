# Batch benchmarks

Run the fixed [workloads](../../benchmarks/workloads.json) from the repository root:

```sh
npm ci --ignore-scripts
npm run build
node benchmarks/batch.mjs
uv run --project packages/python --frozen python benchmarks/batch.py
go test -run '^$' -bench=BenchmarkConvert -benchmem -benchtime=2s -count=10
```

On an Apple M5 Max, the 4,640-byte email workload took 0.375 ms ([TypeScript](typescript.jsonl)), 3.696 ms ([Python](python.jsonl)) and 0.266 ms ([Go](go-summary.txt)). These historical snapshots were recorded in different commits (TypeScript and Go `3633e7d`, Python `2819fde`). JavaScript measures 1,000 conversions after 20 warm-ups, Python measures five after one warm-up, and Go reports the median of ten runs calibrated for two seconds. To compare current releases, rerun the same workload on the same machine and revision.

The JavaScript and Python baselines use their parser's built-in HTML renderer. The library additionally builds a text fallback, checks limits and records degradation. Their HTML output sizes differ. Python peak bytes are from a separate tracemalloc pass, Go B/op from the Go benchmark harness. Timings are machine-specific observations. Repeat with larger samples before using the data for capacity planning.

The full browser ESM bundle can be measured with esbuild 0.28.1 using dist/index.js, --bundle --minify --format=esm --platform=browser and an output file outside the source tree. gzip -n removes timestamp variance.

The Slack comparison measures the same Markdown inputs through two different Slack delivery formats. mdto-messages serializes Block Kit messages, while slackify-markdown 5.0.0 serializes mrkdwn text. Output sizes include the corresponding envelope. Install slackify-markdown in a separate directory and run `node benchmarks/compare-slack.mjs /path/to/slackify-markdown/dist/index.js`. Five measured runs follow one warm-up. [Measured results](slack.jsonl)
