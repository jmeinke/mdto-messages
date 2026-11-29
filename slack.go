package mdto

import (
	"sort"
	"unicode/utf16"
)

func slackInline(c chunk, entities []Entity) []SlackElement {
	encoded := utf16.Encode([]rune(c.text))
	end := c.offset + len(encoded)
	points := map[int]bool{c.offset: true, end: true}
	var relevant []Entity
	for _, e := range entities {
		if e.Offset < end && e.Offset+e.Length > c.offset {
			relevant = append(relevant, e)
			points[max(c.offset, e.Offset)] = true
			points[min(end, e.Offset+e.Length)] = true
		}
	}
	var edges []int
	for x := range points {
		edges = append(edges, x)
	}
	sort.Ints(edges)
	var elements []SlackElement
	for i, left := range edges[:len(edges)-1] {
		right := edges[i+1]
		el := SlackElement{Type: "text", Text: string(utf16.Decode(encoded[left-c.offset : right-c.offset]))}
		style := SlackTextStyle{}
		for _, e := range relevant {
			if e.Offset <= left && left < e.Offset+e.Length {
				switch e.Type {
				case "text_link":
					el.Type = "link"
					el.URL = e.URL
				case "pre":
					style["code"] = true
				case "strikethrough":
					style["strike"] = true
				default:
					style[e.Type] = true
				}
			}
		}
		if len(style) > 0 {
			el.Style = style
		}
		elements = append(elements, el)
	}
	return elements
}

func slackSection(node *Node, kind string) (SlackElement, bool) {
	var text stream
	text.visit(node, false)
	if text.err != nil || text.length == 0 {
		return SlackElement{}, false
	}
	spans := text.entities
	if kind == "rich_text_preformatted" {
		spans = nil
	}
	return SlackElement{Type: kind, Elements: slackInline(chunk{text: text.out.String()}, spans)}, true
}

func inlineOrParagraph(n *Node) bool {
	switch n.Kind {
	case "text", "strong", "em", "a", "code", "del", "br", "p":
		return true
	default:
		return false
	}
}

func slackList(node *Node, depth int, out *[]SlackElement) bool {
	if depth > 8 {
		return false
	}
	style, start := SlackListStyle("bullet"), 0
	if node.Kind == "ol" {
		style = "ordered"
		start = *node.Start - 1
		if start < 0 {
			return false
		}
	}
	var items []SlackElement
	flush := func() {
		if len(items) == 0 {
			return
		}
		offset := 0
		if style == "ordered" {
			offset = start
		}
		*out = append(*out, SlackElement{Type: "rich_text_list", Style: style, Offset: offset, Indent: depth, Elements: items})
		start += len(items)
		items = nil
	}
	for _, item := range node.Children {
		if item.Kind != "li" {
			return false
		}
		var body, nested []*Node
		for _, child := range item.Children {
			if child.Kind == "ul" || child.Kind == "ol" {
				nested = append(nested, child)
				continue
			}
			if !inlineOrParagraph(child) || len(nested) > 0 {
				return false
			}
			body = append(body, child)
		}
		entry, ok := slackSection(&Node{Kind: "li", Children: body}, "rich_text_section")
		if !ok {
			return false
		}
		items = append(items, entry)
		if len(nested) > 0 {
			flush()
		}
		for _, sub := range nested {
			if !slackList(sub, depth+1, out) {
				return false
			}
		}
	}
	flush()
	return true
}

func structuredSlack(root *Node) ([]SlackElement, bool) {
	var out []SlackElement
	var ordinary []*Node
	flush := func() {
		if len(ordinary) > 0 {
			section, ok := slackSection(&Node{Kind: "document", Children: ordinary}, "rich_text_section")
			if ok {
				out = append(out, section)
			}
			ordinary = nil
		}
	}
	for _, node := range root.Children {
		switch node.Kind {
		case "p", "h1", "h2", "h3", "h4", "h5", "h6":
			ordinary = append(ordinary, node)
			continue
		}
		flush()
		kind := "rich_text_section"
		switch node.Kind {
		case "ul", "ol":
			if !slackList(node, 0, &out) {
				return nil, false
			}
			continue
		case "pre":
			kind = "rich_text_preformatted"
		case "blockquote":
			kind = "rich_text_quote"
			for _, child := range node.Children {
				if child.Kind != "p" {
					return nil, false
				}
			}
		default:
			return nil, false
		}
		element, ok := slackSection(node, kind)
		if !ok {
			return nil, false
		}
		out = append(out, element)
	}
	flush()
	return out, len(out) > 0
}
