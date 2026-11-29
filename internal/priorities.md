# Scope and acceptance · 2026-11-29

| Priority | Acceptance evidence |
|---|---|
| P0 · preserve content and protect the caller | Fix entity decoding, zero-based lists, repeated citations, loose paragraphs and linked images. Enforce URL policy, text/HTML separation, Unicode and resource limits, typed errors and capped input buffering. Exercise code and link interactions in the renderer. |
| P1 · interoperable native APIs | TypeScript, Go and Python packages; common paste profiles; eight explicit API content profiles; shared fixtures and comparison of generated document trees. Distinguish verified data shapes from receiving-client claims. |
| P1 · release integrity | MIT license, dependency notices, runtime SBOM, advisory checks, source secret scan, Go race/fuzz checks, package install verification and an unprivileged hosted CI definition. |
| P2 · operational cost | Benchmarks for six workloads, baseline parser measurements, CPython memory and Go allocations. Record package size separately from dependency size. |
| Deferred after evaluation | Streaming exposes a finalizing byte buffer. Live incremental previews, a Rust/WASM core and additional delivery protocols need a concrete consumer and conformance evidence. Existing API adapters supply sendable content fields. No external sending or publication is needed to consume the library locally. |

Remaining release-side acceptance is recorded in docs/release.md.
