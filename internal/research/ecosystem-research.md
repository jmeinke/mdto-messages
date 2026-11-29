# Ecosystem survey, 2026-11-29

Search terms included Markdown to WhatsApp, Slack blocks, Telegram MarkdownV2, streaming, markdown-it-py and Goldmark. Discovery used GitHub, npm, PyPI, pkg.go.dev and crates.io. Selected batch parsers, multi-target converters and API-specific implementations. Snapshot links point to inspected sources or manifests. The license column records repository metadata, not permission to transplant individual components.

| Project | Last commit date | Reported license | Inspected file |
|---|---|---|---|
| markedjs/marked | 2026-11-27 | NOASSERTION | [src/Instance.ts](https://github.com/markedjs/marked/blob/fe0d3496e940442f7df964e28030034512cb050f/src/Instance.ts) |
| remarkjs/remark | 2026-09-27 | MIT | [packages/remark/index.js](https://github.com/remarkjs/remark/blob/1146b3a274fc1f4607111e5d6607a3a769a0e89a/packages/remark/index.js) |
| executablebooks/markdown-it-py | 2026-11-10 | MIT | [markdown_it/main.py](https://github.com/executablebooks/markdown-it-py/blob/d504583a458edfa399ee800074244fceec288862/markdown_it/main.py) |
| Python-Markdown/markdown | 2026-11-27 | BSD-3-Clause | [markdown/core.py](https://github.com/Python-Markdown/markdown/blob/6c359afebabad18c6c4cc54b92f3c9787f2b19cc/markdown/core.py) |
| pulldown-cmark/pulldown-cmark | 2026-11-26 | MIT | [pulldown-cmark/src/lib.rs](https://github.com/pulldown-cmark/pulldown-cmark/blob/8c29cfd259168a82af5fe741319079ed07b103de/pulldown-cmark/src/lib.rs) |
| barbashov/telegramify-markdown-go | 2026-11-20 | NOASSERTION | [go.mod](https://github.com/barbashov/telegramify-markdown-go/blob/526356c31a1475c8a71108be688eb696cf7b2d02/go.mod) |
| sudoskys/telegramify-markdown | 2026-10-30 | MIT | [src/telegramify_markdown/__init__.py](https://github.com/sudoskys/telegramify-markdown/blob/3535c87ecc41e7861bc5f4ffa400871bc93e9075/src/telegramify_markdown/__init__.py) |
| gptvibe/markdown-to | 2026-03-19 | unverified | [src/converter/convert.ts](https://github.com/gptvibe/markdown-to/blob/f7085b16cd4c0cdd7b37b23118f7443e14c7ac05/src/converter/convert.ts) |
| drsound/markdown-to-whatsapp | 2026-08-25 | MIT | [package.json](https://github.com/drsound/markdown-to-whatsapp/blob/e5dc6417f380efd7e14be808084788428e365934/package.json) |
| TryGhost/mobiledoc-kit | 2026-07-03 | MIT | [package.json](https://github.com/TryGhost/mobiledoc-kit/blob/2575bc10756faf5171ec6d3544115c433cfcaf85/package.json) |
| mjmlio/mjml | 2026-10-23 | MIT | [packages/mjml-core/src/index.js](https://github.com/mjmlio/mjml/blob/40ddfbb4c04e13dd9572aa0d5b1c58826a163289/packages/mjml-core/src/index.js) |

[mdwire core](https://github.com/minjun0219/mdwire/blob/6e74b970412f582213cb928ffadf272fc52392ce/crates/mdwire-core/src/lib.rs) exposes eight channels at this revision, including separate Slack Markdown and mrkdwn. Its streaming parser, sink and splitting logic solve message-delivery problems. This is the strongest alternative for bot API consumers. WhatsApp, email clipboard policy and composer-specific outputs are absent from that channel enum.

[Golden tests and CommonMark cases in Marked](https://github.com/markedjs/marked/tree/5c0869f8ab352219eef03202b31a2fba6d957efc/test) complement our own output tests. Marked's lexer exposes table cell tokens and nested inline tokens. Its npm tarball for 18.3.0 declares MIT, zero runtime dependencies and 620056 bytes unpacked. Its upstream repository includes component-specific licenses. No source was copied.

The WhatsApp converter offers width-dependent tables, clipboard and an MCP interface. The markdown-to app uses a remark tree and aggregates degradation warnings. Its license was unverified. MJML compiles complete email layouts and adds document-level concerns outside the clipboard fragment use case. The Python Telegram library exposes entity output as well as convenience functions. Its Go counterpart focuses on MarkdownV2 and splitting. Scope and escaping differ between these modes.

Discovery links: [Go package](https://pkg.go.dev/github.com/discapes/telegramify-md-go), [PyPI](https://pypi.org/project/md2tgmd/), [crates.io](https://crates.io/crates/pulldown-cmark), [npm mdwire](https://www.npmjs.com/package/@minjun0219/mdwire). Full advisory, release-footprint and open-issue comparisons for alternatives remain outstanding.

Registry triage also covered slackify-markdown 5.0.0, markdown-to-slack-blocks 1.6.1, md-to-whatsapp 0.2.3, emailmd 0.13.3 and @minjun0219/mdwire 0.2.1. Each npm record declared MIT. Reproduce with `npm view <name>@<version> name version license repository.url`. Package-specific license files require inspection before source reuse.

[Follow-up source snapshots](candidate-snapshots.json) record eight direct comparisons, including Goldmark and markdown-it implementation files. Run GitHub API reads of the listed revision and source paths to reproduce. Reference-project open issue counts include pull requests; test-related path counts measure discovery only.
