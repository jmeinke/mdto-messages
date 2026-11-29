"""Generated from spec/diagnostics.json."""

# fmt: off
DIAGNOSTICS = {
    "RAW_HTML_LITERAL": {
        "severity": "warning",
        "action": "Embedded HTML was displayed as literal text."
    },
    "LINK_OMITTED": {
        "severity": "warning",
        "action": "The label was retained and its destination omitted."
    },
    "IMAGE_AS_LINK": {
        "severity": "warning",
        "action": "The image became a description with a link when allowed."
    },
    "TABLE_AS_ROWS": {
        "severity": "warning",
        "action": "Cells became labeled rows."
    },
    "UNSUPPORTED_LITERAL": {
        "severity": "warning",
        "action": "Unsupported markup was preserved where available."
    },
    "AMBIGUOUS_MARKER": {
        "severity": "warning",
        "action": "A literal marker was retained. The receiving composer can reinterpret it."
    },
    "FORMAT_AS_TEXT": {
        "severity": "warning",
        "action": "Formatting was reduced to readable text or target-specific emphasis."
    },
    "ENTITY_SIMPLIFIED": {
        "severity": "warning",
        "action": "Overlapping formatting was simplified to preserve a link or code span."
    },
    "EMPTY_MESSAGE": {
        "severity": "warning",
        "action": "An empty draft produced no message payload."
    },
    "MENTION_AS_TEXT": {
        "severity": "warning",
        "action": "An angle marker was made visible as ordinary text."
    }
}
# fmt: on
