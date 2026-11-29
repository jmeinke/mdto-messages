package mdto

import (
	"fmt"
	"sort"
	"strings"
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

func slackSection(node *documentNode, kind string) (SlackElement, bool) {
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

func inlineOrParagraph(n *documentNode) bool {
	switch n.Kind {
	case "text", "strong", "em", "a", "code", "del", "br", "p":
		return true
	default:
		return false
	}
}

func slackList(node *documentNode, depth int, out *[]SlackElement) bool {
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
		var body, nested []*documentNode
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
		entry, ok := slackSection(&documentNode{Kind: "li", Children: body}, "rich_text_section")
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

// Keep room below Slack's recommended 4000-character text limit for the
// truncation indicator and multipart suffix, even when escaping expands text.
const slackFallbackLimit = 3900

func slackFallback(text string) string {
	remaining := slackFallbackLimit
	for i, r := range text {
		switch r {
		case '&':
			remaining -= len("&amp;")
		case '<', '>':
			remaining -= len("&lt;")
		default:
			remaining -= utf16.RuneLen(r)
		}
		if remaining < 0 {
			return textEscape.Replace(text[:i]) + "…"
		}
	}
	return textEscape.Replace(text)
}

// Slack budgets a body in UTF-16 units of the equivalent text. Reserve two
// units between document blocks, as in the plain document projection.
type slackBatch struct {
	messages []SlackBody
	current  []SlackElement
	fallback []string
	length   int
	loss     bool
}

func (b *slackBatch) flush() {
	if len(b.current) > 0 {
		b.messages = append(b.messages, SlackBody{Text: slackFallback(strings.Join(b.fallback, "\n\n")), Blocks: []SlackBlock{{Type: "rich_text", Elements: b.current}}})
		b.current = nil
		b.fallback = nil
		b.length = 0
	}
}

func (b *slackBatch) remaining() int {
	if len(b.current) == 0 {
		return slackLimit
	}
	return slackLimit - b.length - 2
}

func (b *slackBatch) add(elements []SlackElement, text string) {
	if len(elements) == 0 {
		return
	}
	size := units(text)
	if len(b.current) > 0 {
		if b.length+2+size > slackLimit {
			b.flush()
		} else {
			b.length += 2
		}
	}
	b.current = append(b.current, elements...)
	b.fallback = append(b.fallback, text)
	b.length += size
}

func flattenNode(node *documentNode) *stream {
	text := new(stream)
	text.visit(node, false)
	return text
}

func (b *slackBatch) section(text *stream, kind string) {
	entities := text.entities
	if kind == "rich_text_preformatted" {
		entities = nil
	}
	rest := text.out.String()
	offset := 0
	for len(rest) > 0 {
		end := len(rest)
		if text.length > slackLimit {
			end = chunkEnd(rest, b.remaining())
			if end == 0 {
				// Leave a supplementary scalar intact if only one unit remains.
				b.flush()
				continue
			}
		}
		part := rest[:end]
		spans := slackInline(chunk{text: part, offset: offset}, entities)
		b.add([]SlackElement{{Type: kind, Elements: spans}}, part)
		rest = rest[end:]
		if rest != "" {
			offset += units(part)
			b.flush()
		}
	}
}

func listSlice(node *documentNode, from, to int) *documentNode {
	part := *node
	part.Children = node.Children[from:to]
	if part.Kind == "ol" {
		start := *part.Start + from
		part.Start = &start
	}
	return &part
}

func (b *slackBatch) list(node *documentNode, text *stream) {
	var native []SlackElement
	if !slackList(node, 0, &native) {
		b.loss = true
		b.section(text, "rich_text_section")
		return
	}
	if text.length <= slackLimit {
		b.add(native, text.out.String())
		return
	}
	from, size := 0, 0
	var lines []string
	emit := func(to int) {
		if from < to {
			var elements []SlackElement
			slackList(listSlice(node, from, to), 0, &elements)
			b.add(elements, strings.Join(lines, "\n"))
		}
		from, size = to, 0
		lines = nil
	}
	for i := range node.Children {
		item := flattenNode(listSlice(node, i, i+1))
		if item.length > slackLimit {
			emit(i)
			b.loss = true
			b.section(item, "rich_text_section")
			from = i + 1
			continue
		}
		if len(lines) > 0 {
			size++ // Each consecutive item contributes one newline.
		}
		if size+item.length > b.remaining() {
			emit(i)
			b.flush()
		}
		size += item.length
		lines = append(lines, item.out.String())
	}
	emit(len(node.Children))
}

func slackMessages(doc document, all *stream, policy Policy) (Batch, error) {
	var b slackBatch
	for _, node := range doc.Root.Children {
		text := flattenNode(node)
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
		b.messages = nil
		warnings = append(warnings, "EMPTY_MESSAGE")
	}
	if policy == Strict && len(warnings) > 0 {
		return Batch{}, ErrLoss
	}
	messages := make([]MessageBody, len(b.messages))
	for i, body := range b.messages {
		if len(b.messages) > 1 {
			body.Text += fmt.Sprintf(" (%d/%d)", i+1, len(b.messages))
		}
		messages[i] = body
	}
	return Batch{Messages: messages, Diagnostics: notices(warnings)}, nil
}
