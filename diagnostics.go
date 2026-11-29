// Code generated from spec/diagnostics.json. DO NOT EDIT.

package mdto

// Diagnostic describes a detected transformation or loss.
type Diagnostic struct {
	Code     string `json:"code"`
	Severity string `json:"severity"`
	Action   string `json:"action"`
}

// Describe looks up a code in the shared diagnostic catalog.
func Describe(code string) (Diagnostic, bool) {
	switch code {
	case "RAW_HTML_LITERAL":
		return Diagnostic{code, "warning", "Embedded HTML was displayed as literal text."}, true
	case "LINK_OMITTED":
		return Diagnostic{code, "warning", "The label was retained and its destination omitted."}, true
	case "IMAGE_AS_LINK":
		return Diagnostic{code, "warning", "The image became a description with a link when allowed."}, true
	case "TABLE_AS_ROWS":
		return Diagnostic{code, "warning", "Cells became labeled rows."}, true
	case "UNSUPPORTED_LITERAL":
		return Diagnostic{code, "warning", "Unsupported markup was preserved where available."}, true
	case "AMBIGUOUS_MARKER":
		return Diagnostic{code, "warning", "A literal marker was retained. The receiving composer can reinterpret it."}, true
	case "FORMAT_AS_TEXT":
		return Diagnostic{code, "warning", "Formatting was reduced to readable text or target-specific emphasis."}, true
	case "ENTITY_SIMPLIFIED":
		return Diagnostic{code, "warning", "Overlapping formatting was simplified to preserve a link or code span."}, true
	case "EMPTY_MESSAGE":
		return Diagnostic{code, "warning", "An empty draft produced no message payload."}, true
	case "MENTION_AS_TEXT":
		return Diagnostic{code, "warning", "An angle marker was made visible as ordinary text."}, true
	default:
		return Diagnostic{}, false
	}
}
