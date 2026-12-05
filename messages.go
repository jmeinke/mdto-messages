package mdto

import (
	"bytes"
	"encoding/json"
	"fmt"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"unicode"
	"unicode/utf16"
	"unicode/utf8"
)

// documentNode describes one semantic element in a parsed document.
type documentNode struct {
	Kind     string          `json:"kind"`
	Children []*documentNode `json:"children"`
	Text     *string         `json:"text,omitempty"`
	URL      string          `json:"url,omitempty"`
	Start    *int            `json:"start,omitempty"`
	// Style is a fixed inline style for opt-in email tables; never serialized.
	Style string `json:"-"`
}

// document is the portable v1 semantic projection.
type document struct {
	Version  int           `json:"version"`
	Root     *documentNode `json:"root"`
	Warnings []string      `json:"warnings"`
}

// parseDocument produces the semantic tree used to build message bodies.
func parseDocument(input string, options Options) (document, error) {
	value, r, err := renderDocument(input, HTML, options)
	if err != nil {
		return document{}, err
	}
	root := &documentNode{Kind: "document", Children: normalizeNodes(value.nodes)}
	return document{Version: 1, Root: root, Warnings: r.warnings}, nil
}

// Entity is a Telegram formatting range in UTF-16 units.
type Entity struct {
	Type   string `json:"type"`
	Offset int    `json:"offset"`
	Length int    `json:"length"`
	URL    string `json:"url,omitempty"`
}

// TelegramBody is a sendMessage request body without recipient details.
type TelegramBody struct {
	Text     string   `json:"text"`
	Entities []Entity `json:"entities"`
}

// Batch contains one or more request bodies and conversion diagnostics.
type Batch struct {
	Messages    []MessageBody `json:"messages"`
	Diagnostics []Diagnostic  `json:"diagnostics"`
}
type stream struct {
	out                strings.Builder
	length             int
	entities           []Entity
	table              bool
	flattenedStructure bool
	hasSlackStructure  bool
	err                error
}

func (s *stream) add(text string) {
	if s.err != nil {
		return
	}
	s.length += units(text)
	if s.length > 262144 {
		s.err = ErrLimit
		return
	}
	s.out.WriteString(text)
}
func (s *stream) visit(n *documentNode, pre bool) {
	if s.err != nil {
		return
	}
	start := s.length
	switch n.Kind {
	case "blockquote", "pre", "ul", "ol":
		s.hasSlackStructure = true
	}
	if n.Kind == "blockquote" {
		s.flattenedStructure = true
	}
	switch n.Kind {
	case "text":
		s.add(*n.Text)
		return
	case "hr":
		s.add("—")
		return
	case "br":
		s.add("\n")
		return
	case "table":
		s.table = true
		var rows []*documentNode
		for _, sec := range n.Children {
			rows = append(rows, sec.Children...)
		}
		if len(rows) == 0 {
			return
		}
		labels := []string{}
		for _, c := range rows[0].Children {
			h := stream{}
			h.visit(c, false)
			labels = append(labels, h.out.String())
		}
		if len(rows) == 1 {
			s.add(strings.Join(labels, " | "))
		}
		for i, row := range rows[1:] {
			if i > 0 {
				s.add("\n\n")
			}
			for j, c := range row.Children {
				if j > 0 {
					s.add("\n")
				}
				label := "Column " + strconv.Itoa(j+1)
				if j < len(labels) && labels[j] != "" {
					label = labels[j]
				}
				s.add(label + ": ")
				s.visit(c, false)
			}
		}
		return
	}
	for i, c := range n.Children {
		if n.Kind == "li" && (c.Kind == "ul" || c.Kind == "ol") {
			s.flattenedStructure = true
		}
		switch n.Kind {
		case "ul", "ol":
			if i > 0 {
				s.add("\n")
			}
			if n.Kind == "ul" {
				s.add("- ")
			} else {
				s.add(strconv.Itoa(*n.Start+i) + ". ")
			}
		case "document", "blockquote":
			if i > 0 {
				s.add("\n\n")
			}
		case "div":
			// In a footnote the first paragraph follows a generated label.
			if i > 1 {
				s.add("\n\n")
			}
		case "li":
			if i > 0 && (c.Kind == "p" || c.Kind == "ul" || c.Kind == "ol" || c.Kind == "pre" || c.Kind == "blockquote" || c.Kind == "table" || c.Kind == "hr") {
				s.add("\n")
			}
		}
		s.visit(c, pre || n.Kind == "pre")
	}
	style := ""
	switch n.Kind {
	case "strong", "h1", "h2", "h3", "h4", "h5", "h6":
		style = "bold"
	case "a":
		style = "text_link"
	case "del":
		style = "strikethrough"
	case "em":
		style = "italic"
	case "code", "pre":
		style = n.Kind
	}
	if !pre && style != "" && s.length > start {
		s.entities = append(s.entities, Entity{style, start, s.length - start, n.URL})
	}
}

type chunk struct {
	text   string
	offset int
}

// chunkEnd returns a byte boundary for a chunk budgeted in UTF-16 units.
func chunkEnd(text string, limit int) int {
	end, size, preferred := 0, 0, 0
	for end < len(text) {
		r, n := utf8.DecodeRuneInString(text[end:])
		width := utf16.RuneLen(r)
		if size+width > limit {
			if preferred > 0 {
				return preferred
			}
			break
		}
		end += n
		if r == '\n' && 2*size >= limit {
			preferred = end
		}
		size += width
	}
	return end
}

func split(text string, limit int) []chunk {
	chunks := []chunk{}
	offset := 0
	for len(text) > 0 {
		end := chunkEnd(text, limit)
		chunkText := text[:end]
		chunks = append(chunks, chunk{chunkText, offset})
		offset += units(chunkText)
		text = text[end:]
	}
	return chunks
}

var discordURL = regexp.MustCompile(`[Hh][Tt][Tt][Pp][Ss]?://[^[:space:]\p{Z}\x{0085}\x{FEFF}<>]+`)

// Resolve whole URL destinations before splitting. The escaping pass only
// recognizes already canonical URLs, so a truncated prefix cannot expand.
func discordContent(text string, escapeMarkdown bool) string {
	var b strings.Builder
	escape := func(part string) {
		if !escapeMarkdown {
			b.WriteString(part)
			return
		}
		for _, r := range part {
			if strings.ContainsRune("\\`*_~|<>#[]()-+.", r) {
				b.WriteByte('\\')
			}
			b.WriteRune(r)
		}
	}
	start := 0
	for _, loc := range discordURL.FindAllStringIndex(text, -1) {
		href := text[loc[0]:loc[1]]
		excess := strings.Count(href, ")") - strings.Count(href, "(")
		for excess > 0 && strings.HasSuffix(href, ")") {
			href = href[:len(href)-1]
			excess--
		}
		end := loc[0] + len(href)
		if !escapeMarkdown {
			href = normalizeDestination(href)
		}
		if !allowedDestination(href) {
			continue
		}
		escape(text[start:loc[0]])
		if escapeMarkdown && (strings.ContainsAny(href, "*~|`[]") || strings.Contains(href, "__")) {
			b.WriteString("<" + href + ">")
		} else {
			b.WriteString(href)
		}
		start = end
	}
	escape(text[start:])
	return b.String()
}

func blankMessage(text string) bool {
	return strings.IndexFunc(text, func(r rune) bool { return !unicode.IsSpace(r) && r != '\ufeff' }) == -1
}

func singleMessage(input string, target Target, opts Options) (Batch, error) {
	draft, e := ConvertWith(input, target, opts)
	if e != nil {
		return Batch{}, e
	}
	text := draft.Text
	out := Batch{[]MessageBody{}, draft.Diagnostics}
	if blankMessage(text) {
		if opts.Policy == Strict {
			return Batch{}, ErrLoss
		}
		out.Diagnostics = append(out.Diagnostics, notices([]string{"EMPTY_MESSAGE"})...)
		return out, nil
	}
	var body MessageBody
	switch target {
	case "whatsapp":
		if units(text) > 4096 {
			return Batch{}, ErrLimit
		}
		body = WhatsAppBody{"whatsapp", "text", WhatsAppText{text, false}}
	case "viber":
		if units(text) > 7000 {
			return Batch{}, ErrLimit
		}
		body = ViberBody{"text", text}
	case "threema":
		if len(text) > 3500 {
			return Batch{}, ErrLimit
		}
		body = ThreemaBody{text}
	case "teams":
		body = TeamsBody{TeamsContent{"html", *draft.HTML}}
	case "google-chat":
		if strings.Contains(text, "<") {
			if opts.Policy == Strict {
				return Batch{}, ErrLoss
			}
			text = strings.ReplaceAll(text, "<", "‹")
			out.Diagnostics = append(out.Diagnostics, notices([]string{"MENTION_AS_TEXT"})...)
		}
		body = GoogleChatBody{text, "MARKUP_SYNTAX_CHAT"}
	}
	if target == "teams" || target == "google-chat" {
		var encoded bytes.Buffer
		encoder := json.NewEncoder(&encoded)
		encoder.SetEscapeHTML(false)
		if e := encoder.Encode(body); e != nil {
			return Batch{}, e
		}
		limit := 32000
		if target == "teams" {
			limit = 24000
		}
		if encoded.Len()-1 > limit {
			return Batch{}, ErrLimit
		}
	}
	out.Messages = append(out.Messages, body)
	return out, nil
}

// ToMessages builds provider-specific API bodies for target.
func ToMessages(markdown string, target Target) (Batch, error) {
	return ToMessagesWith(markdown, target, Options{})
}

// ToMessagesWith builds provider-specific bodies using the supplied options.
func ToMessagesWith(markdown string, target Target, options Options) (Batch, error) {
	opts, err := options.validated()
	if err != nil {
		return Batch{}, err
	}
	if opts.AIDraft || opts.TableMode != TableAuto {
		return Batch{}, fmt.Errorf("%w: AIDraft and TableMode are supported only by ConvertWith", ErrInvalidInput)
	}
	switch target {
	case "whatsapp", "viber", "threema", "teams", "google-chat":
		return singleMessage(markdown, target, opts)
	}

	limits := map[Target]int{"telegram": 4096, "slack": 3000, "discord": 1000}
	limit, ok := limits[target]
	if !ok {
		return Batch{}, fmt.Errorf("%w %q: expected whatsapp, google-chat, slack, telegram, discord, threema, viber or teams", ErrUnknownTarget, target)
	}
	doc, e := parseDocument(markdown, opts)
	if e != nil {
		return Batch{}, e
	}
	s := stream{}
	s.visit(doc.Root, false)
	if s.err != nil {
		return Batch{}, s.err
	}
	if target == Slack {
		return slackMessages(doc, &s, opts.Policy)
	}
	sort.SliceStable(s.entities, func(i, j int) bool {
		a, b := s.entities[i], s.entities[j]
		if a.Offset == b.Offset {
			return a.Length > b.Length
		}
		return a.Offset < b.Offset
	})
	seen := map[Entity]bool{}
	unique := s.entities[:0]
	for _, entity := range s.entities {
		if !seen[entity] {
			unique = append(unique, entity)
			seen[entity] = true
		}
	}
	s.entities = unique
	warnings := doc.Warnings
	text := s.out.String()
	if s.table {
		warnings = append(warnings, "TABLE_AS_ROWS")
	}
	if s.flattenedStructure || target == "discord" && len(s.entities) > 0 {
		warnings = append(warnings, "FORMAT_AS_TEXT")
	}
	if target == "discord" {
		plainOptions := opts
		if plainOptions.Policy == Strict {
			plainOptions.Policy = Readable
		}
		plain, e := ConvertWith(markdown, Plaintext, plainOptions)
		if e != nil {
			return Batch{}, e
		}
		text = discordContent(plain.Text, false)
		if units(text) > 262144 {
			return Batch{}, ErrLimit
		}
	}
	if blankMessage(text) {
		warnings = append(warnings, "EMPTY_MESSAGE")
	}
	if target == "telegram" {
		var links, retainedCode []Entity
		for _, entity := range s.entities {
			if entity.Type == "text_link" {
				links = append(links, entity)
			}
		}
		overlaps := func(entity Entity, spans []Entity) bool {
			for _, other := range spans {
				if entity.Offset < other.Offset+other.Length && other.Offset < entity.Offset+entity.Length {
					return true
				}
			}
			return false
		}
		isCode := func(e Entity) bool { return e.Type == "code" || e.Type == "pre" }
		for _, entity := range s.entities {
			if isCode(entity) && !overlaps(entity, links) {
				retainedCode = append(retainedCode, entity)
			}
		}
		var kept []Entity
		for _, entity := range s.entities {
			if isCode(entity) {
				if overlaps(entity, links) {
					continue
				}
			} else if overlaps(entity, retainedCode) {
				continue
			}
			kept = append(kept, entity)
		}
		if len(kept) != len(s.entities) {
			warnings = append(warnings, "ENTITY_SIMPLIFIED")
		}
		s.entities = kept
	}
	if opts.Policy == Strict && len(warnings) > 0 {
		return Batch{}, ErrLoss
	}
	out := Batch{[]MessageBody{}, notices(warnings)}
	if blankMessage(text) {
		return out, nil
	}
	for _, c := range split(text, limit) {
		switch target {
		case "telegram":
			end := c.offset + units(c.text)
			spans := []Entity{}
			for _, e := range s.entities {
				left, right := max(c.offset, e.Offset), min(end, e.Offset+e.Length)
				if right > left {
					e.Offset = left - c.offset
					e.Length = right - left
					spans = append(spans, e)
				}
			}
			if len(spans) > 100 || blankMessage(c.text) {
				return Batch{}, ErrLimit
			}
			out.Messages = append(out.Messages, TelegramBody{c.text, spans})
		case "discord":
			out.Messages = append(out.Messages, DiscordBody{discordContent(c.text, true), AllowedMentions{[]string{}}})
		}
	}
	return out, nil
}
