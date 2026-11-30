# Native parsers and portable document fixtures

**Status** Accepted for 0.1.0.

A single Rust core would share parser behavior and allow streaming experiments, as mdwire demonstrates. It would also introduce WASM loading in browsers, Python bindings and a separate Go integration strategy. The current packages need no CGO, Node subprocess, platform-specific Python wheel or WASM loader.

The cost is maintaining three parser adapters. The shared document schema, fixed output corpus and generated differential cases make differences observable. If the compatibility corpus grows faster than the adapters can track it, benchmark a shared core on the same documents before changing architecture. Source Markdown is accepted; conversion and delivery remain separate.

The module root preserves the released Go import path and root version tags. The Go package identifier is `mdto`; a hyphen cannot appear in a Go identifier. npm ships compiled ESM, type declarations and license notices through an explicit files list. Python builds its wheel from `packages/python`. Moving TypeScript within this repository would not exclude it from the Go module archive.
