package mdto

import (
	"bytes"
	"fmt"
	"net/url"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"unicode"
	"unicode/utf16"
	"unicode/utf8"

	"golang.org/x/net/idna"
	"golang.org/x/text/unicode/norm"

	"github.com/yuin/goldmark"
	"github.com/yuin/goldmark/ast"
	"github.com/yuin/goldmark/extension"
	ext "github.com/yuin/goldmark/extension/ast"
	gmparser "github.com/yuin/goldmark/parser"
	gmtext "github.com/yuin/goldmark/text"
	"github.com/yuin/goldmark/util"
)

func units(s string) int {
	n := 0
	for _, r := range s {
		n += utf16.RuneLen(r)
	}
	return n
}

type renderer struct {
	workUnits     int
	opts          Options
	target        Target
	source        []byte
	nodes, budget int
	rich          bool
	marker        string
	warnings      []string
	tables        *tableSource // opt-in only: source lines of table candidates
	hasTable      bool
}

func (r *renderer) warn(code string) error {
	if r.opts.Policy == Strict {
		return ErrLoss
	}
	for _, w := range r.warnings {
		if w == code {
			return nil
		}
	}
	r.warnings = append(r.warnings, code)
	return nil
}

var absoluteLink = regexp.MustCompile(`^(?:[Hh][Tt][Tt][Pp][Ss]?://[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*(?::[0-9]{1,5})?(?:[/?#][^\s]*)?|[Mm][Aa][Ii][Ll][Tt][Oo]:[A-Za-z0-9.!#$%&'*+=?^_{}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*(?:\?[^\s]*)?)$`)
var characterReference = regexp.MustCompile(`\\[[:punct:]]|&(?:#[xX][0-9A-Fa-f]{1,6}|#[0-9]{1,7}|[A-Za-z][A-Za-z0-9]+);`)

func decodeMarkdown(value []byte) string {
	return characterReference.ReplaceAllStringFunc(string(value), func(token string) string {
		if token[0] == '\\' {
			return token[1:]
		}
		if token[1] != '#' {
			return string(util.ResolveEntityNames([]byte(token)))
		}
		digits := token[2 : len(token)-1]
		base := 10
		if digits[0] == 'x' || digits[0] == 'X' {
			digits, base = digits[1:], 16
		}
		number, err := strconv.ParseUint(digits, base, 32)
		if err != nil || number > utf8.MaxRune {
			return string(utf8.RuneError)
		}
		r := rune(number)
		if !utf8.ValidRune(r) || unicode.IsControl(r) && r != '\t' && r != '\n' && r != '\r' ||
			(r >= 0xfdd0 && r <= 0xfdef) || r&0xffff >= 0xfffe {
			return string(utf8.RuneError)
		}
		return string(r)
	})
}

func allowedDestination(href string) bool {
	_, err := url.PathUnescape(href)
	return err == nil && absoluteLink.MatchString(href) && !invalidURLCharacters(href)
}

func invalidURLCharacters(href string) bool {
	return strings.ContainsAny(href, "\\<>\"\uFEFF") || strings.IndexFunc(href, func(c rune) bool {
		return unicode.IsSpace(c) || unicode.IsControl(c)
	}) >= 0
}

// IDNA lookup maps Unicode labels and enforces DNS length and hyphen constraints.
var internationalHost = idna.New(idna.MapForLookup(), idna.BidiRule(), idna.VerifyDNSLength(true), idna.Transitional(false))

// Normalize international HTTP hostnames while preserving the original path, port and scheme.
func normalizeDestination(href string) string {
	scheme, rest, ok := strings.Cut(href, "://")
	if !ok || !(strings.EqualFold(scheme, "http") || strings.EqualFold(scheme, "https")) {
		return href
	}
	end := strings.IndexAny(rest, "/?#")
	if end < 0 {
		end = len(rest)
	}
	host, _, _ := strings.Cut(rest[:end], ":")
	if strings.IndexFunc(host, func(r rune) bool { return r > 127 }) < 0 {
		return href
	}
	if invalidURLCharacters(href) {
		return href
	}
	for _, r := range host {
		if r != '-' && r != '.' && !unicode.IsLetter(r) && !unicode.IsNumber(r) && !unicode.IsMark(r) {
			return href
		}
	}
	ascii, err := internationalHost.ToASCII(host)
	if err != nil {
		return href
	}
	return scheme + "://" + ascii + rest[len(host):]
}

// Keep an authored Latin-script host readable without displaying lookalike
// characters from other scripts. Preserve the scheme, port and path verbatim.
func displayDestination(authored, ascii string) string {
	if authored == ascii {
		return ascii
	}
	scheme, rest, _ := strings.Cut(authored, "://")
	host, _, _ := strings.Cut(rest, ":")
	if end := strings.IndexAny(host, "/?#"); end >= 0 {
		host = host[:end]
	}
	display := norm.NFC.String(host)
	for _, r := range display {
		basic := r >= 'a' && r <= 'z' || r >= 'A' && r <= 'Z' || r >= '0' && r <= '9' || r == '.' || r == '-'
		latin := (r >= 0x00C0 && r <= 0x024F || r >= 0x1E00 && r <= 0x1EFF) && unicode.IsLetter(r)
		if !basic && !latin {
			return ascii
		}
	}
	return scheme + "://" + display + rest[len(host):]
}

func (r *renderer) mobileChat() bool {
	return r.target == WhatsApp || r.target == GoogleChat
}

func isHostnameLabel(label fragment, display string) bool {
	if len(label.nodes) != 1 || label.nodes[0].Kind != "text" {
		return false
	}
	_, host, _ := strings.Cut(display, "://")
	if end := strings.IndexAny(host, ":/?#"); end >= 0 {
		host = host[:end]
	}
	// Fold ASCII letters only. International hostname labels may still contain
	// ASCII capitals, but a Unicode lookalike must not disappear.
	fold := func(r rune) rune {
		if r >= 'A' && r <= 'Z' {
			return r + ('a' - 'A')
		}
		return r
	}
	return strings.Map(fold, label.text) == strings.Map(fold, host)
}

func (r *renderer) link(label fragment, authored string) (fragment, error) {
	if r.opts.AIDraft && allowedDestination(normalizeDestination(authored)) {
		if cleaned := stripTracking(authored); cleaned != authored {
			if label.text == authored && len(label.nodes) == 1 && label.nodes[0].Kind == "text" {
				label = literal(cleaned)
			}
			authored = cleaned
		}
	}
	href := normalizeDestination(authored)
	if !allowedDestination(href) {
		return label, r.warn("LINK_OMITTED")
	}
	if containsKind(label.nodes, "a") {
		plain := literal(label.text)
		label.nodes, label.htmlUnits = plain.nodes, plain.htmlUnits
	}
	display := displayDestination(authored, href)
	if label.text == "" || label.text == authored && display != authored {
		label = literal(display)
	}
	scheme, _, _ := strings.Cut(href, ":")
	web := r.mobileChat() && (strings.EqualFold(scheme, "http") || strings.EqualFold(scheme, "https"))
	if web && isHostnameLabel(label, display) {
		label.text = display
	} else if label.text != display {
		if web {
			if label.webLinkSuffix != "" {
				label.text += " "
			}
			label.text += ": " + display
		} else {
			label.text += " (" + display + ")"
			label.displaySuffix = true
		}
	}
	label.webLinkSuffix = ""
	if web {
		label.webLinkSuffix = display
		if label.text == display {
			label.leadingWebURL = display
		}
	}
	return element(&documentNode{Kind: "a", URL: href}, label), nil
}
func (r *renderer) table(n *ext.Table, depth int) (fragment, error) {
	if n.ChildCount() > 257 {
		return fragment{}, ErrLimit
	}
	enhanced := r.opts.enhanced()
	if enhanced {
		if malformedTable(n, r.source) {
			if p, ok := r.verbatimTable(n); ok {
				if r.marker != "" && strings.ContainsAny(p.text, "*_~`") {
					return p, r.warn("AMBIGUOUS_MARKER")
				}
				return p, nil
			}
		}
		r.hasTable = true
	}
	mode := r.opts.TableMode
	marker := r.marker
	if mode == TableCode {
		r.marker = "" // Code cells hold plain text without chat markers.
	}
	rows := [][]fragment{}
	for row := n.FirstChild(); row != nil; row = row.NextSibling() {
		if row.ChildCount() > 32 {
			r.marker = marker
			return fragment{}, ErrLimit
		}
		cells := []fragment{}
		for cell := row.FirstChild(); cell != nil; cell = cell.NextSibling() {
			p, e := r.visit(cell, depth+2)
			if e != nil {
				r.marker = marker
				return fragment{}, e
			}
			cells = append(cells, p)
		}
		rows = append(rows, cells)
	}
	r.marker = marker
	if len(rows) == 0 {
		return fragment{}, nil
	}
	head := rows[0]
	var labels, cards []string
	cost := 0
	for _, cell := range head {
		labels = append(labels, cell.text)
		cost += units(cell.text)
	}
	if cost*(len(rows)-1) > r.budget {
		return fragment{}, ErrLimit
	}
	if mode == TableCode {
		return r.codeTable(rows)
	}
	styled := enhanced && r.target == Email && mode == TableAuto
	columnLabel := func(j int) string {
		label := "Column " + strconv.Itoa(j+1)
		if j < len(labels) && labels[j] != "" {
			label = labels[j]
			if head[j].webLinkSuffix != "" {
				label += " "
			}
		}
		return label
	}
	stacked := enhanced && r.target == WhatsApp
	namedRows := stacked && len(head) > 1 && len(head[0].nodes) == 1 && head[0].nodes[0].Kind == "text" &&
		strings.IndexFunc(head[0].text, func(c rune) bool { return !unicode.IsLetter(c) && c != ' ' }) == -1
	card := func(lines []string) string {
		if r.mobileChat() && !stacked {
			return "- " + strings.Join(lines, " · ")
		}
		return strings.Join(lines, "\n")
	}
	var header, body []fragment
	for i, row := range rows {
		tag := "td"
		if i == 0 {
			tag = "th"
		}
		var cells []fragment
		var lines []string
		for j, c := range row {
			node := &documentNode{Kind: tag}
			if styled {
				node.Style = emailCellStyle(tableAlignment(n, j))
			}
			cells = append(cells, element(node, c))
			if i > 0 {
				value := c.text
				if (r.mobileChat() || enhanced) && value == "" {
					value = "—"
				}
				lines = append(lines, columnLabel(j)+": "+value)
			}
		}
		tr := wrap("tr", join(cells, ""))
		if i == 0 {
			header = append(header, tr)
		} else {
			body = append(body, tr)
			if namedRows && len(row[0].nodes) == 1 {
				first := row[0].nodes[0]
				if first.Kind == "strong" && len(first.Children) == 1 && first.Children[0].Kind == "text" &&
					strings.IndexFunc(*first.Children[0].Text, unicode.IsLetter) >= 0 {
					lines[0] = row[0].text
				}
			}
			cards = append(cards, card(lines))
		}
	}
	separator := "\n\n"
	if r.mobileChat() && !stacked {
		separator = "\n"
	}
	s := strings.Join(cards, separator)
	if len(cards) == 0 {
		s = strings.Join(labels, " | ")
		if enhanced {
			var lines []string
			for j := range labels {
				lines = append(lines, columnLabel(j)+": —")
			}
			s = card(lines)
		}
	}
	if mode == TableCards && r.rich {
		bodyRows := rows[1:]
		if len(bodyRows) == 0 {
			bodyRows = [][]fragment{make([]fragment, len(head))}
		}
		var paragraphs []fragment
		for _, row := range bodyRows {
			var fields []fragment
			for i, value := range row {
				if i > 0 {
					fields = append(fields, wrap("br", literal("")))
				}
				if value.text == "" {
					value = literal("—")
				}
				fields = append(fields, literal(columnLabel(i)+": "), value)
			}
			paragraphs = append(paragraphs, wrap("p", join(fields, "")))
		}
		out := join(paragraphs, "")
		out.text = s
		return out, r.warn("TABLE_AS_ROWS")
	}
	if styled && r.rich {
		table := element(&documentNode{Kind: "table", Style: emailTableStyle}, join([]fragment{wrap("thead", join(header, "")), wrap("tbody", join(body, ""))}, ""))
		table.text = s
		return table, nil
	}
	if !r.rich || r.target == "slack" {
		var lines []fragment
		for i, line := range strings.Split(s, "\n") {
			if i > 0 {
				lines = append(lines, wrap("br", fragment{text: "\n"}))
			}
			lines = append(lines, literal(line))
		}
		return wrap("p", join(lines, "")), r.warn("TABLE_AS_ROWS")
	}
	table := wrap("table", join([]fragment{wrap("thead", join(header, "")), wrap("tbody", join(body, ""))}, ""))
	table.text = s
	return table, nil
}

// codeTable renders pipe-separated rows as one code block without padding.
func (r *renderer) codeTable(rows [][]fragment) (fragment, error) {
	cell := strings.NewReplacer(`\`, `\\`, "|", `\|`, "\n", " ")
	lines := make([]string, 0, len(rows))
	for _, row := range rows {
		values := make([]string, 0, len(row))
		for _, c := range row {
			value := cell.Replace(c.text)
			if value == "" {
				value = "—"
			}
			values = append(values, value)
		}
		lines = append(lines, strings.Join(values, " | "))
	}
	s := strings.Join(lines, "\n")
	p := wrap("pre", wrap("code", literal(s)))
	if e := r.warn("TABLE_AS_ROWS"); e != nil {
		return fragment{}, e
	}
	switch {
	case r.rich:
		return p, nil
	case r.marker != "" && r.target != Threema:
		return r.draftCode(p, s, true)
	default:
		return p, r.warn("FORMAT_AS_TEXT")
	}
}

func (r *renderer) code(value string, block bool) (fragment, error) {
	p := wrap("code", literal(value))
	if block {
		p = wrap("pre", p)
	}
	if !r.rich && r.opts.AIDraft && r.marker != "" && r.target != Threema {
		return r.draftCode(p, value, block)
	}
	if !r.rich {
		if r.marker != "" && r.target != "threema" && !strings.Contains(value, "`") {
			fence := "`"
			if block || r.target == "viber" {
				fence = "```"
			}
			p.text = fence + p.text + fence
		} else {
			return p, r.warn("FORMAT_AS_TEXT")
		}
	}
	return p, nil
}
func (r *renderer) visit(n ast.Node, depth int) (fragment, error) {
	p, e := r.renderNode(n, depth)
	if e != nil {
		return fragment{}, e
	}
	r.workUnits += units(p.text) + p.htmlUnits
	if r.workUnits > 4194304 {
		return fragment{}, ErrLimit
	}
	return p, nil
}
func (r *renderer) renderNode(n ast.Node, depth int) (fragment, error) {
	r.nodes++
	if depth > 48 || r.nodes > 8192 {
		return fragment{}, ErrLimit
	}
	switch t := n.(type) {
	case *mathNode:
		value := t.raw
		if !t.oversized {
			if converted, ok := convertMath(t.body, t.dollar); ok {
				value = converted
			}
		}
		p := literal(value)
		if r.marker != "" && strings.ContainsAny(p.text, "*_~`") {
			return p, r.warn("AMBIGUOUS_MARKER")
		}
		return p, nil
	case *ast.Text:
		p := literal(decodeMarkdown(t.Value(r.source)))
		if r.opts.AIDraft {
			var e error
			if p, e = r.draftText(p.text); e != nil {
				return fragment{}, e
			}
		}
		if r.marker != "" && strings.ContainsAny(p.text, "*_~`") {
			if e := r.warn("AMBIGUOUS_MARKER"); e != nil {
				return fragment{}, e
			}
		}
		if t.HardLineBreak() {
			p = join([]fragment{p, wrap("br", fragment{text: "\n"})}, "")
		} else if t.SoftLineBreak() {
			p = join([]fragment{p, literal("\n")}, "")
		}
		return p, nil
	case *ast.String:
		return literal(string(t.Value)), nil
	case *ast.CodeSpan:
		var b strings.Builder
		for c := t.FirstChild(); c != nil; c = c.NextSibling() {
			if v, ok := c.(*ast.Text); ok {
				b.Write(v.Value(r.source))
			}
		}
		return r.code(strings.ReplaceAll(b.String(), "\n", " "), false)
	case *ast.FencedCodeBlock, *ast.CodeBlock:
		return r.code(strings.TrimSuffix(string(n.Lines().Value(r.source)), "\n"), true)
	case *ast.HTMLBlock:
		part := literal(strings.TrimSuffix(string(t.Text(r.source)), "\n"))
		_, previousRaw := n.PreviousSibling().(*ast.HTMLBlock)
		_, nextRaw := n.NextSibling().(*ast.HTMLBlock)
		if previousRaw || nextRaw {
			part = wrap("p", part)
		}
		return part, r.warn("RAW_HTML_LITERAL")
	case *ast.RawHTML:
		return literal(strings.TrimSuffix(string(n.Text(r.source)), "\n")), r.warn("RAW_HTML_LITERAL")
	case *ext.FootnoteLink:
		return literal(fmt.Sprintf("[%d]", t.Index)), nil
	case *ext.FootnoteBacklink:
		return literal(""), nil
	case *ast.ThematicBreak:
		return wrap("hr", fragment{text: "—"}), nil
	case *ast.AutoLink:
		href := string(t.URL(r.source))
		if t.AutoLinkType == ast.AutoLinkEmail && !strings.HasPrefix(href, "mailto:") {
			href = "mailto:" + href
		}
		return r.link(literal(string(t.Label(r.source))), href)
	case *ext.Table:
		return r.table(t, depth)
	case *ext.TaskCheckBox:
		if t.IsChecked {
			return literal("☑ "), nil
		}
		return literal("☐ "), nil
	}
	return r.renderContainer(n, depth)
}

func (r *renderer) renderContainer(n ast.Node, depth int) (fragment, error) {
	parts := []fragment{}
	for c := n.FirstChild(); c != nil; c = c.NextSibling() {
		v, e := r.visit(c, depth+1)
		if e != nil {
			return fragment{}, e
		}
		// Goldmark can append an invisible backlink directly to a footnote
		// ending in a list instead of attaching it to a paragraph.
		if c.Kind() != ext.KindFootnoteBacklink {
			parts = append(parts, v)
		}
	}
	sep := "\n\n"
	if r.opts.Policy == Compact {
		sep = "\n"
	}
	switch t := n.(type) {
	case *ext.Footnote:
		label := literal(fmt.Sprintf("[%d] ", t.Index))
		if r.opts.AIDraft && r.target == Email && len(parts) > 0 && len(parts[0].nodes) == 1 && parts[0].nodes[0].Kind == "p" {
			// Keep the label inside the first paragraph so mail clients do not
			// render it on a line of its own.
			first := parts[0]
			paragraph := first.nodes[0]
			paragraph.Children = append(label.nodes, paragraph.Children...)
			first.text = label.text + first.text
			first.htmlUnits += label.htmlUnits
			first.leadingWebURL = ""
			parts[0] = first
			return wrap("div", join(parts, sep)), nil
		}
		return wrap("div", join([]fragment{label, join(parts, sep)}, "")), nil
	case *ext.FootnoteList, *ast.Document:
		return join(parts, sep), nil
	case *ast.ListItem:
		return renderItem(t, parts), nil
	case *ast.List:
		var numbers []int
		if r.opts.AIDraft && t.IsOrdered() {
			numbers = make([]int, 0, len(parts))
			for c := t.FirstChild(); c != nil; c = c.NextSibling() {
				number, ok := sourceItemNumber(c, r.source)
				if !ok {
					number = t.Start + len(numbers)
				}
				numbers = append(numbers, number)
			}
		}
		return renderList(t, parts, numbers, r.opts.AIDraft && r.target == WhatsApp), nil
	case *ast.Blockquote:
		p := wrap("blockquote", join(parts, sep))
		if !r.rich {
			native := r.target == WhatsApp || r.target == GoogleChat || r.target == Telegram || r.target == Discord
			if r.opts.AIDraft || native {
				p.text = "> " + strings.ReplaceAll(p.text, "\n", "\n> ")
			}
			if !native {
				return p, r.warn("FORMAT_AS_TEXT")
			}
		}
		return p, nil
	}

	if r.opts.AIDraft && !r.rich {
		flattenLinkParentheses(parts)
	}
	p := join(parts, "")
	switch t := n.(type) {
	case *ast.Paragraph:
		return wrap("p", p), nil
	case *ast.TextBlock, *ext.TableCell:
		return p, nil
	case *ast.Heading:
		delimiter := r.marker
		if child, ok := n.FirstChild().(*ast.Emphasis); ok && child.Level == 2 && n.ChildCount() == 1 {
			delimiter = ""
		}
		if r.opts.AIDraft && containsKind(p.nodes, "strong") {
			delimiter = ""
		}
		return r.styled("h"+strconv.Itoa(t.Level), delimiter, p, !r.rich)
	case *ast.Emphasis:
		if (r.target == WhatsApp || r.opts.AIDraft) && t.Level == 1 && t.ChildCount() == 1 {
			if digit, ok := t.FirstChild().(*ast.Text); ok {
				start, stop := digit.Segment.Start, digit.Segment.Stop
				if start >= 2 && stop+1 < len(r.source) &&
					r.source[start-1] == '*' && r.source[stop] == '*' &&
					isDigit(r.source[start-2]) && isDigit(r.source[stop+1]) &&
					strings.Trim(p.text, "0123456789") == "" {
					p = literal("*" + p.text + "*")
					if r.opts.AIDraft && r.marker != "" && r.target != WhatsApp {
						return p, r.warn("AMBIGUOUS_MARKER")
					}
					return p, nil
				}
			}
		}
		if t.Level == 2 {
			return r.styled("strong", r.marker, p, !r.rich && r.marker == "")
		}
		delimiter := "_"
		if r.target == Telegram {
			delimiter = "__"
		}
		return r.styled("em", delimiter, p, !r.rich && r.marker == "")
	case *ext.Strikethrough:
		delimiter := "~"
		if r.marker == "**" {
			delimiter = "~~"
		}
		return r.styled("del", delimiter, p, !r.rich && r.marker == "")
	case *ast.Image:
		if err := r.warn("IMAGE_AS_LINK"); err != nil {
			return fragment{}, err
		}
		return r.link(p, decodeMarkdown(t.Destination))
	case *ast.Link:
		return r.link(p, decodeMarkdown(t.Destination))
	default:
		if len(parts) == 0 {
			p = literal(string(n.Text(r.source)))
		}
		return p, r.warn("UNSUPPORTED_LITERAL")
	}
}

func isDigit(c byte) bool { return c >= '0' && c <= '9' }

func (r *renderer) styled(tag, delimiter string, p fragment, loss bool) (fragment, error) {
	p = wrap(tag, p)
	if r.marker != "" && delimiter != "" {
		prefix := strings.TrimSuffix(p.text, p.webLinkSuffix)
		if p.webLinkSuffix == "" {
			p.text = delimiter + p.text + delimiter
		} else if styled := strings.TrimRightFunc(prefix, isLinkSpace); styled != "" {
			gap := prefix[len(styled):]
			if gap == "" {
				gap = " "
			}
			p.text = delimiter + styled + delimiter + gap + p.webLinkSuffix
		}
	}
	if loss {
		return p, r.warn("FORMAT_AS_TEXT")
	}
	return p, nil
}

func renderItem(item *ast.ListItem, parts []fragment) fragment {
	i := 0
	for c := item.FirstChild(); c != nil; c = c.NextSibling() {
		if c.Kind() == ext.KindFootnoteBacklink {
			continue
		}
		if i > 0 {
			separator := "\n"
			if c.Kind() == ast.KindParagraph {
				separator = "\n\n"
			}
			parts[i].text = separator + parts[i].text
		}
		i++
	}
	out := wrap("li", join(parts, ""))
	if block := item.FirstChild(); block != nil {
		_, out.renderedTask = block.FirstChild().(*ext.TaskCheckBox)
	}
	return out
}

// renderList numbers items consecutively unless numbers lists the authored
// number of each item.
func renderList(list *ast.List, parts []fragment, numbers []int, taskMarkers bool) fragment {
	node := &documentNode{Kind: "ul"}
	if list.IsOrdered() {
		start := list.Start
		node.Kind = "ol"
		node.Start = &start
	}
	for i := range parts {
		prefix := "- "
		if list.IsOrdered() {
			number := list.Start + i
			if i < len(numbers) {
				number = numbers[i]
			}
			prefix = strconv.Itoa(number) + ". "
		} else if taskMarkers && parts[i].renderedTask {
			prefix = ""
		}
		parts[i].text = prefix + strings.ReplaceAll(parts[i].text, "\n", "\n  ")
	}
	return element(node, join(parts, "\n"))
}

// Goldmark accepts empty tasks and "[x]word". Keep these literal in WhatsApp
// drafts, as the other parsers do. Delegate valid items to the native parser.
type draftTaskParser struct{ gmparser.InlineParser }

func (p draftTaskParser) Parse(parent ast.Node, reader gmtext.Reader, ctx gmparser.Context) ast.Node {
	line, _ := reader.PeekLine()
	if len(line) < 5 || line[2] != ']' || line[3] != ' ' && line[3] != '\t' ||
		len(bytes.Trim(line[4:], " \t\r\n")) == 0 {
		return nil
	}
	return p.InlineParser.Parse(parent, reader, ctx)
}

// Give unused source notes a number before Goldmark prunes its footnote list.
type preserveSourceNotes struct{}

func (preserveSourceNotes) Transform(doc *ast.Document, _ gmtext.Reader, _ gmparser.Context) {
	ast.Walk(doc, func(n ast.Node, enter bool) (ast.WalkStatus, error) {
		if list, ok := n.(*ext.FootnoteList); ok && enter {
			for c := list.FirstChild(); c != nil; c = c.NextSibling() {
				if note, ok := c.(*ext.Footnote); ok && note.Index < 0 {
					list.Count++
					note.Index = list.Count
				}
			}
		}
		return ast.WalkContinue, nil
	})
}

func renderDocument(markdown string, target Target, options Options) (fragment, *renderer, error) {
	opts, err := options.validated()
	if err != nil {
		return fragment{}, nil, err
	}
	// Four-byte scalars consume two UTF-16 units, so this is a cheap upper bound.
	if len(markdown) > opts.MaxInputLength*3 {
		return fragment{}, nil, fmt.Errorf("%w: input has %d bytes, exceeding the %d UTF-16 unit budget", ErrLimit, len(markdown), opts.MaxInputLength)
	}
	inputUnits := units(markdown)
	if inputUnits > opts.MaxInputLength {
		return fragment{}, nil, fmt.Errorf("%w: input length %d exceeds %d UTF-16 units", ErrLimit, inputUnits, opts.MaxInputLength)
	}
	if !utf8.ValidString(markdown) || strings.IndexFunc(markdown, func(c rune) bool { return c < 32 && c != '\n' && c != '\r' && c != '\t' || c == 0xfffe || c == 0xffff }) >= 0 {
		return fragment{}, nil, ErrInvalidInput
	}
	markdown = strings.TrimPrefix(markdown, "\ufeff")
	markdown = strings.NewReplacer("\r\n", "\n", "\r", "\n").Replace(markdown)
	r := renderer{opts: opts, target: target, source: []byte(markdown), warnings: []string{}, budget: min(262144, 1024+32*inputUnits)}
	switch target {
	case "html", "email", "teams", "slack":
		r.rich = true
	case "whatsapp", "threema", "viber", "google-chat":
		r.marker = "*"
	case "telegram", "discord":
		r.marker = "**"
	case "signal", "plaintext":
	default:
		return fragment{}, nil, fmt.Errorf("%w %q: expected plaintext, html, email, whatsapp, google-chat, slack, telegram, discord, threema, viber, teams or signal", ErrUnknownTarget, target)
	}
	parserOptions := []gmparser.Option{gmparser.WithASTTransformers(util.Prioritized(preserveSourceNotes{}, 998))}
	if opts.enhanced() {
		r.tables = &tableSource{lines: map[int]tableLine{}}
		// Lower values run first: record lines before the table extension
		// (priority 200) slices the paragraph.
		parserOptions = append(parserOptions, gmparser.WithParagraphTransformers(util.Prioritized(r.tables, 150)))
	}
	if opts.AIDraft {
		parserOptions = append(parserOptions,
			gmparser.WithInlineParsers(util.Prioritized(mathParser{}, 50)),
			gmparser.WithASTTransformers(util.Prioritized(aiDraftTransformer{}, 999)))
	}
	extensions := []goldmark.Extender{extension.Table, extension.Strikethrough, extension.Footnote}
	if opts.AIDraft && target == WhatsApp {
		parserOptions = append(parserOptions, gmparser.WithInlineParsers(util.Prioritized(draftTaskParser{extension.NewTaskCheckBoxParser()}, 0)))
	} else {
		extensions = append(extensions, extension.TaskList)
	}
	parser := goldmark.New(goldmark.WithExtensions(extensions...), goldmark.WithParserOptions(parserOptions...))
	tree := parser.Parser().Parse(gmtext.NewReader(r.source))
	value, err := r.visit(tree, 0)
	if err != nil {
		return fragment{}, nil, err
	}
	if max(units(value.text), value.htmlUnits) > r.budget {
		return fragment{}, nil, ErrLimit
	}
	sort.Strings(r.warnings)
	return value, &r, nil
}

// Convert renders a Markdown draft for target using the default options.
func Convert(markdown string, target Target) (Result, error) {
	return ConvertWith(markdown, target, Options{})
}

// ConvertWith renders a Markdown draft for target using the supplied options.
func ConvertWith(markdown string, target Target, options Options) (Result, error) {
	value, r, err := renderDocument(markdown, target, options)
	if err != nil {
		return Result{}, err
	}
	out := Result{Target: target, Text: value.text, Diagnostics: notices(r.warnings), HasTable: r.hasTable}
	out.Format = "text"

	if r.marker != "" {
		out.Format = "markers"
	}
	if r.rich {
		out.Format = "html"
		var b strings.Builder
		writeHTML(&b, value.nodes)
		s := b.String()
		out.HTML = &s
	}
	return out, nil
}
