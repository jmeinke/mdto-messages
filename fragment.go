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
	text          string
	nodes         []*documentNode
	htmlUnits     int
	endsInWebLink bool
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

func linkBoundary(endsInWebLink bool, next string) string {
	if endsInWebLink && next != "" {
		ch, _ := utf8.DecodeRuneInString(next)
		if !unicode.IsSpace(ch) && ch != '\uFEFF' {
			return " "
		}
	}
	return ""
}

func join(parts []fragment, sep string) fragment {
	var text strings.Builder
	var result fragment
	for i, part := range parts {
		if i > 0 && sep != "" {
			text.WriteString(linkBoundary(result.endsInWebLink, sep))
			result.endsInWebLink = false
			text.WriteString(sep)
		}
		if part.text != "" {
			text.WriteString(linkBoundary(result.endsInWebLink, part.text))
			text.WriteString(part.text)
			result.endsInWebLink = part.endsInWebLink
		}
		result.nodes = append(result.nodes, part.nodes...)
		result.htmlUnits += part.htmlUnits
	}
	result.text = text.String()
	return result
}

func opening(n *documentNode) string {
	switch {
	case n.Kind == "a":
		return "<a href=\"" + html.EscapeString(n.URL) + "\">"
	case n.Kind == "ol" && *n.Start != 1:
		return "<ol start=\"" + strconv.Itoa(*n.Start) + "\">"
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

func containsLink(nodes []*documentNode) bool {
	for _, n := range nodes {
		if n.Kind == "a" || containsLink(n.Children) {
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
