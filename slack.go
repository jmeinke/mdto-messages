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

const slackLimit = 3000

// Slack budgets a body in UTF-16 units of the equivalent text. Reserve two
// units between document blocks, as in the plain document projection.
type slackBatch struct {
	messages []MessageBody
	current  []SlackElement
	length   int
	loss     bool
}

func (b *slackBatch) flush() {
	if len(b.current) > 0 {
		b.messages = append(b.messages, SlackBody{Blocks: []SlackBlock{{Type: "rich_text", Elements: b.current}}})
		b.current = nil
		b.length = 0
	}
}

func (b *slackBatch) add(elements []SlackElement, size int) {
	if len(elements) == 0 {
		return
	}
	if len(b.current) > 0 {
		if b.length+2+size > slackLimit {
			b.flush()
		} else {
			b.length += 2
		}
	}
	b.current = append(b.current, elements...)
	b.length += size
}

func flattenNode(node *Node) *stream {
	text := new(stream)
	text.visit(node, false)
	return text
}

func (b *slackBatch) section(text *stream, kind string) {
	for _, c := range split(text.out.String(), slackLimit) {
		entities := text.entities
		if kind == "rich_text_preformatted" {
			entities = nil
		}
		b.add([]SlackElement{{Type: kind, Elements: slackInline(c, entities)}}, units(c.text))
		if text.length > slackLimit {
			b.flush()
		}
	}
}

func listSlice(node *Node, from, to int) *Node {
	part := *node
	part.Children = node.Children[from:to]
	if part.Kind == "ol" {
		start := *part.Start + from
		part.Start = &start
	}
	return &part
}

func (b *slackBatch) list(node *Node, text *stream) {
	var native []SlackElement
	if !slackList(node, 0, &native) {
		b.loss = true
		b.section(text, "rich_text_section")
		return
	}
	if text.length <= slackLimit {
		b.add(native, text.length)
		return
	}
	b.flush()
	from, size := 0, 0
	emit := func(to int) {
		if from < to {
			var elements []SlackElement
			slackList(listSlice(node, from, to), 0, &elements)
			b.add(elements, size)
			b.flush()
		}
		from, size = to, 0
	}
	for i := range node.Children {
		item := flattenNode(listSlice(node, i, i+1))
		if size+1+item.length > slackLimit {
			emit(i)
		}
		if item.length > slackLimit {
			b.loss = true
			b.section(item, "rich_text_section")
			from = i + 1
		} else {
			if i > from {
				size++
			}
			size += item.length
		}
	}
	emit(len(node.Children))
}

func slackMessages(doc Document, all *stream, policy Policy) (Batch, error) {
	b := slackBatch{messages: []MessageBody{}}
	for _, node := range doc.Root.Children {
		text := flattenNode(node)
		if text.length > slackLimit {
			b.flush()
		}
		kind := "rich_text_section"
		switch node.Kind {
		case "text", "p", "h1", "h2", "h3", "h4", "h5", "h6", "table":
		case "div":
			b.loss = b.loss || text.hasSlackStructure
		case "ul", "ol":
			b.list(node, text)
			continue
		case "pre":
			kind = "rich_text_preformatted"
			if text.length == 0 {
				b.loss = true
			}
		case "blockquote":
			kind = "rich_text_quote"
			if text.length == 0 {
				b.loss = true
			}
			for _, child := range node.Children {
				if child.Kind != "p" {
					kind = "rich_text_section"
					b.loss = true
					break
				}
			}
		default:
			b.loss = true
		}
		b.section(text, kind)
	}
	b.flush()
	warnings := doc.Warnings
	if all.table {
		warnings = append(warnings, "TABLE_AS_ROWS")
	}
	if b.loss {
		warnings = append(warnings, "FORMAT_AS_TEXT")
	}
	if blankMessage(all.out.String()) {
		b.messages = []MessageBody{}
		warnings = append(warnings, "EMPTY_MESSAGE")
	}
	if policy == Strict && len(warnings) > 0 {
		return Batch{}, ErrLoss
	}
	return Batch{Messages: b.messages, Diagnostics: notices(warnings)}, nil
}
