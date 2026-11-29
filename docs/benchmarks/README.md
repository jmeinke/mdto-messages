# Batch benchmarks

Use the fixed data in workloads.json under benchmarks/. From the repository root run node benchmarks/batch.mjs, the installed project Python with benchmarks/batch.py, and go test -run '^$' -bench=BenchmarkConvert -benchmem -benchtime=3x from the repository root. Raw outputs are alongside this file.

On an Apple M5 Max the 4,640-byte medium workload took about 0.97 ms in TypeScript (median) and 0.36 ms in Go (three iterations).

The JavaScript and Python baselines use their parser's built-in HTML renderer. The library additionally builds a text fallback, checks limits and records degradation. Their HTML output sizes differ. Python peak bytes are from a separate tracemalloc pass, Go B/op from the Go benchmark harness. Timings are machine-specific observations. Repeat with larger samples before using the data for capacity planning.

The full browser ESM bundle can be measured with esbuild 0.27.2 using dist/index.js, --bundle --minify --format=esm --platform=browser and an output file outside the source tree. gzip -n removes timestamp variance.

The Slack comparison measures the same Markdown inputs through two different Slack delivery formats. mdto-messages serializes Block Kit messages, while slackify-markdown 5.0.0 serializes mrkdwn text. Output sizes include the corresponding envelope. Install slackify-markdown in a separate directory and run `node benchmarks/compare-slack.mjs /path/to/slackify-markdown/dist/index.js`. Five measured runs follow one warm-up. [Measured results](slack.jsonl)
