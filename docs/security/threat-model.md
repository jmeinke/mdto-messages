# Threat model and boundaries

Untrusted Markdown enters a native batch parser. The converter may allocate memory and CPU within its caller. It must never execute source code or fetch external resources. Only fixed semantic tags and attributes are generated. Embedded HTML becomes escaped text; images become labeled destinations. Absolute HTTP, HTTPS or mailto links must pass per-language validation. Relative links lose their destination with a diagnostic. The messaging functions create data objects in memory. Credentials, remote IDs, network and clipboard access belong to the application.

| Boundary | Enforced limit or behavior |
|---|---|
| Input | 32,768 UTF-16 units by default, configurable through 131,072 units. Invalid Unicode and forbidden control characters produce INVALID_INPUT. Byte buffers hold up to 131072 bytes. |
| Traversal | At most 8192 visited nodes and depth 48, with native parser structures affecting the boundary for borderline inputs. |
| Tables | At most 32 columns and 256 body rows. Repeated labels are checked before expansion. |
| Intermediate work | Cumulative rendered fragment text and HTML capped at 4194304 UTF-16 units. |
| Output | Smaller of 262144 units and 1024 + 32 × input units, per draft representation. |
| Links | No raw HTML, external image fetch, inline CSS, scripts or automatic delivery. API link labels and hrefs are separate fields where supported. |
| Recipients | Discord content disables mentions; Slack uses text/link elements; Telegram uses explicit entities. Formatting is created by the converter. |
| CI | Read-only contents token, immutable action revisions, registry permissions isolated to explicit environment-gated release jobs, pinned secret scanner with verified checksum. |

The parser runs before tree limits are applied. An input byte ceiling bounds request size but is not a wall-clock deadline or a process memory sandbox. If hard latency or memory isolation is needed, place the converter in a worker with limits enforced by the host. User-authored links can still point to misleading HTTP destinations. Security checks attest to the recorded build and published advisory data on the date tested.

Tests cover literal raw HTML, unsafe/relative links, strict loss handling, malformed Unicode, size limits, document projection, repeatable output, code/message boundaries and per-language parser behavior. Go adds native fuzzing and race detection.
