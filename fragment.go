package mdto

import (
	"html"
	"strconv"
	"strings"
	"unicode"
	"unicode/utf8"
)

// A fragment holds the target's text and the semantic nodes from which rich
// output is serialized. htmlUnits tracks the existing escaped-output budget.
type fragment struct {
	renderedTask  bool // only set on a rendered task list item
	text          string
	nodes         []*documentNode
	htmlUnits     int
	leadingWebURL string
	webLinkSuffix string // terminal destination and any adjoining sentence punctuation
	displaySuffix bool   // a link whose text ends with " (destination)"
}

var textEscape = strings.NewReplacer("&", "&amp;", "<", "&lt;", ">", "&gt;")

func literal(s string) fragment {
	if s == "" {
		return fragment{}
	}
	escapedUnits := units(s) + 4*strings.Count(s, "&") + 3*(strings.Count(s, "<")+strings.Count(s, ">"))
	return fragment{
		text:      s,
		nodes:     []*documentNode{{Kind: "text", Text: &s, Children: []*documentNode{}}},
		htmlUnits: escapedUnits,
	}
}

const sentencePunctuation = ".,!?;:)]}"

func isLinkSpace(r rune) bool { return unicode.IsSpace(r) || r == '\uFEFF' }

// A punctuation run belongs to prose only when it ends at whitespace or the
// document boundary. The lookahead can continue beyond this AST fragment.
func needsLinkSpace(text string, following bool) bool {
	for _, r := range text {
		if !strings.ContainsRune(sentencePunctuation, r) {
			return !isLinkSpace(r)
		}
	}
	return following
}

func join(parts []fragment, sep string) fragment {
	hasWebLink := false
	for _, p := range parts {
		if p.webLinkSuffix != "" {
			hasWebLink = true
			break
		}
	}
	var boundaries []bool
	if hasWebLink {
		boundaries = make([]bool, len(parts)+1)
		for i := len(parts) - 1; i >= 0; i-- {
			next := boundaries[i+1]
			if i+1 < len(parts) && sep != "" {
				next = needsLinkSpace(sep, next)
			}
			boundaries[i] = needsLinkSpace(parts[i].text, next)
		}
	}
	var text strings.Builder
	var result fragment
	urlStart := -1
	for i, part := range parts {
		if i > 0 && sep != "" {
			if urlStart >= 0 && needsLinkSpace(sep, boundaries[i]) {
				text.WriteByte(' ')
			}
			urlStart = -1
			text.WriteString(sep)
		}
		if part.text != "" {
			bare := part.leadingWebURL != "" && strings.HasPrefix(part.text, part.leadingWebURL)
			if text.Len() == 0 && bare {
				result.leadingWebURL = part.leadingWebURL
			}
			insert := urlStart >= 0 && boundaries[i]
			if bare && text.Len() != 0 {
				prev, _ := utf8.DecodeLastRuneInString(text.String())
				insert = insert || (!isLinkSpace(prev) && !strings.ContainsRune("[({", prev))
			}
			if insert {
				text.WriteByte(' ')
				urlStart = -1
			}
			text.WriteString(part.text)
			if part.webLinkSuffix != "" {
				urlStart = text.Len() - len(part.webLinkSuffix)
			} else if urlStart >= 0 && strings.Trim(part.text, sentencePunctuation) != "" {
				urlStart = -1
			}
		}
		result.nodes = append(result.nodes, part.nodes...)
		result.htmlUnits += part.htmlUnits
	}
	result.text = text.String()
	if urlStart >= 0 {
		result.webLinkSuffix = result.text[urlStart:]
	}
	return result
}

func opening(n *documentNode) string {
	switch {
	case n.Kind == "a":
		return "<a href=\"" + html.EscapeString(n.URL) + "\">"
	case n.Kind == "ol" && *n.Start != 1:
		return "<ol start=\"" + strconv.Itoa(*n.Start) + "\">"
	case n.Style != "":
		// Styles are fixed allowlisted constants, never input.
		return "<" + n.Kind + " style=\"" + html.EscapeString(n.Style) + "\">"
	default:
		return "<" + n.Kind + ">"
	}
}

func element(n *documentNode, part fragment) fragment {
	n.Children = part.nodes
	if n.Children == nil {
		n.Children = []*documentNode{}
	}
	part.nodes = []*documentNode{n}
	part.htmlUnits += units(opening(n))
	if n.Kind != "br" && n.Kind != "hr" {
		part.htmlUnits += 3 + len(n.Kind)
	}
	return part
}

func wrap(tag string, part fragment) fragment { return element(&documentNode{Kind: tag}, part) }

func containsKind(nodes []*documentNode, kind string) bool {
	for _, n := range nodes {
		if n.Kind == kind || containsKind(n.Children, kind) {
			return true
		}
	}
	return false
}

func writeHTML(b *strings.Builder, nodes []*documentNode) {
	for _, n := range nodes {
		if n.Kind == "text" {
			textEscape.WriteString(b, *n.Text)
			continue
		}
		b.WriteString(opening(n))
		if n.Kind != "br" && n.Kind != "hr" {
			writeHTML(b, n.Children)
			b.WriteString("</" + n.Kind + ">")
		}
	}
}

// Markdown tokenizer boundaries are private. The portable document exposes
// one node per contiguous text run, with normalized line endings.
func normalizeNodes(nodes []*documentNode) []*documentNode {
	out := make([]*documentNode, 0, len(nodes))
	for i := 0; i < len(nodes); {
		n := nodes[i]
		i++
		if n.Kind == "text" {
			var run strings.Builder
			run.WriteString(*n.Text)
			for i < len(nodes) && nodes[i].Kind == "text" {
				run.WriteString(*nodes[i].Text)
				i++
			}
			s := run.String()
			if strings.ContainsRune(s, '\r') {
				s = strings.ReplaceAll(strings.ReplaceAll(s, "\r\n", "\n"), "\r", "\n")
			}
			n.Text = &s
		} else {
			n.Children = normalizeNodes(n.Children)
		}
		out = append(out, n)
	}
	return out
}
