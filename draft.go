package mdto

import (
	"bytes"
	"net/url"
	"regexp"
	"strconv"
	"strings"
	"unicode"
	"unicode/utf8"

	"github.com/yuin/goldmark/ast"
	ext "github.com/yuin/goldmark/extension/ast"
	gmparser "github.com/yuin/goldmark/parser"
	gmtext "github.com/yuin/goldmark/text"
)

// This file contains the opt-in AI draft profile and table layouts. None of it
// runs unless Options.AIDraft or a TableMode other than TableAuto is selected.

// Bounds keep delimiter scanning linear in the input length.
const (
	maxMathBytes = 1024
	maxMathLines = 32
)

var kindMath = ast.NewNodeKind("MDTOMath")

// mathNode is a delimited formula. raw holds the original source including
// its delimiters; body holds the text between them.
type mathNode struct {
	ast.BaseInline
	raw       string
	body      string
	dollar    bool
	oversized bool
}

func (n *mathNode) Kind() ast.NodeKind { return kindMath }

func (n *mathNode) Dump(source []byte, level int) { ast.DumpHelper(n, source, level, nil, nil) }

// mathParser recognizes paired $…$, $$…$$, \(…\) and \[…\] in prose. Code
// spans, autolinks and raw HTML are tokenized by their own parsers first when
// they start earlier; a candidate containing a backtick is rejected so that a
// later code span keeps its literal source.
type mathParser struct{}

func (mathParser) Trigger() []byte { return []byte{'$', '\\'} }

// A dollar or bracket that continues a bare URL token is part of the URL.
func inBareURL(source []byte, start int) bool {
	from := start
	for from > 0 && start-from < 2048 {
		c := source[from-1]
		if c == ' ' || c == '\t' || c == '\n' || c == '(' || c == '<' {
			break
		}
		from--
	}
	token := bytes.ToLower(source[from:start])
	return start-from == 2048 || bytes.Contains(token, []byte("://")) || bytes.HasPrefix(token, []byte("www."))
}

func (mathParser) Parse(parent ast.Node, block gmtext.Reader, _ gmparser.Context) ast.Node {
	line, segment := block.PeekLine()
	if len(line) < 3 {
		return nil
	}
	source := block.Source()
	var open, closing string
	display := false
	switch {
	case line[0] == '$' && line[1] == '$':
		open, closing, display = "$$", "$$", true
	case line[0] == '$':
		open, closing = "$", "$"
		if line[1] == ' ' || line[1] == '\t' || line[1] == '\n' {
			return nil
		}
		previous, _ := utf8.DecodeLastRune(source[:segment.Start])
		if unicode.IsLetter(previous) || unicode.IsNumber(previous) || previous == '$' {
			return nil
		}
	case line[0] == '\\' && line[1] == '(':
		open, closing = `\(`, `\)`
	case line[0] == '\\' && line[1] == '[':
		open, closing, display = `\[`, `\]`, true
	default:
		return nil
	}
	if inBareURL(source, segment.Start) {
		return nil
	}
	var raw, body []byte
	raw = append(raw, open...)
	current, from := line, len(open)
	for lines := 0; ; lines++ {
		for i := from; i < len(current); i++ {
			c := current[i]
			if c == '`' || (open != closing && bytes.HasPrefix(current[i:], []byte(open))) {
				return nil
			}
			if c == '\n' && !display {
				return nil
			}
			if !bytes.HasPrefix(current[i:], []byte(closing)) || len(body)+i-from == 0 {
				continue
			}
			if open[0] == '\\' && len(body) == 0 && onlyLetters.Match(current[from:i]) {
				return nil
			}
			if open == "$" {
				before := current[i-1]
				if before == '\\' {
					continue
				}
				if before == ' ' || before == '\t' ||
					i+1 < len(current) && (isDigit(current[i+1]) || current[i+1] == '$') {
					return nil
				}
			} else if i > 0 && current[i-1] == '\\' {
				continue
			}
			body = append(body, current[from:i]...)
			raw = append(raw, current[from:i+len(closing)]...)
			block.Advance(i + len(closing))
			return &mathNode{raw: string(raw), body: string(body), dollar: open == "$" && !(integerMath.Match(body) && nearbyEquation(parent, source)), oversized: len(body) > maxMathBytes}
		}
		if !display || lines >= maxMathLines {
			return nil
		}
		body = append(body, current[from:]...)
		raw = append(raw, current[from:]...)
		block.AdvanceLine()
		current, _ = block.PeekLine()
		if current == nil {
			return nil
		}
		from = 0
	}
}

var mathTag = regexp.MustCompile(`<(/?[A-Za-z]|[!@#])[^<>]*>`)

var mathCommands = map[string]string{
	"to": "→", "rightarrow": "→", "leftarrow": "←", "Rightarrow": "⇒", "leftrightarrow": "↔",
	"approx": "≈", "times": "×", "cdot": "·", "pm": "±", "mp": "∓",
	"le": "≤", "leq": "≤", "ge": "≥", "geq": "≥", "ne": "≠",
	"neq": "≠", "lfloor": "⌊", "rfloor": "⌋", "infty": "∞", "ldots": "…",
	"cdots": "⋯", "sum": "∑", "partial": "∂", "in": "∈", "alpha": "α",
	"beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ϵ", "theta": "θ",
	"lambda": "λ", "mu": "μ", "pi": "π", "sigma": "σ", "tau": "τ",
	"phi": "ϕ", "omega": "ω", "Delta": "Δ", "Sigma": "Σ", "Omega": "Ω",
	"zeta": "ζ", "eta": "η", "iota": "ι", "kappa": "κ", "nu": "ν",
	"xi": "ξ", "omicron": "ο", "rho": "ρ", "upsilon": "υ", "chi": "χ",
	"psi": "ψ", "varepsilon": "ε", "vartheta": "ϑ", "varphi": "φ", "varrho": "ϱ",
	"varpi": "ϖ", "varsigma": "ς", "Gamma": "Γ", "Theta": "Θ", "Lambda": "Λ",
	"Xi": "Ξ", "Pi": "Π", "Upsilon": "Υ", "Phi": "Φ", "Psi": "Ψ",
	"int": "∫", "iint": "∬", "iiint": "∭", "oint": "∮", "prod": "∏",
	"coprod": "∐", "bigcup": "⋃", "bigcap": "⋂", "nabla": "∇", "ell": "ℓ",
	"hbar": "ℏ", "Re": "ℜ", "Im": "ℑ", "prime": "′", "degree": "°",
	"circ": "∘", "angle": "∠", "perp": "⊥", "parallel": "∥", "triangle": "△",
	"forall": "∀", "exists": "∃", "nexists": "∄", "emptyset": "∅", "varnothing": "∅",
	"subset": "⊂", "supset": "⊃", "subseteq": "⊆", "supseteq": "⊇", "notin": "∉",
	"ni": "∋", "cup": "∪", "cap": "∩", "setminus": "∖", "mid": "∣",
	"land": "∧", "lor": "∨", "wedge": "∧", "vee": "∨", "neg": "¬",
	"top": "⊤", "bot": "⊥", "equiv": "≡", "sim": "∼", "simeq": "≃",
	"cong": "≅", "propto": "∝", "ll": "≪", "gg": "≫", "lt": "<",
	"gt": ">", "div": "÷", "ast": "∗", "star": "⋆", "bullet": "•",
	"oplus": "⊕", "otimes": "⊗", "odot": "⊙", "mapsto": "↦", "gets": "←",
	"Leftarrow": "⇐", "Leftrightarrow": "⇔", "implies": "⇒", "iff": "⇔", "longrightarrow": "⟶",
	"longleftarrow": "⟵", "Longrightarrow": "⟹", "uparrow": "↑", "downarrow": "↓", "nearrow": "↗",
	"searrow": "↘", "dots": "…", "vdots": "⋮", "ddots": "⋱", "langle": "⟨",
	"rangle": "⟩", "lceil": "⌈", "rceil": "⌉", "vert": "|", "Vert": "‖",
	"lvert": "|", "rvert": "|", "lVert": "‖", "rVert": "‖", "lbrace": "{",
	"rbrace": "}", "sin": "sin", "cos": "cos", "tan": "tan", "cot": "cot",
	"sec": "sec", "csc": "csc", "arcsin": "arcsin", "arccos": "arccos", "arctan": "arctan",
	"sinh": "sinh", "cosh": "cosh", "tanh": "tanh", "coth": "coth", "log": "log",
	"ln": "ln", "lg": "lg", "exp": "exp", "lim": "lim", "max": "max",
	"min": "min", "mod": "mod", "det": "det", "dim": "dim", "gcd": "gcd",
	"sup": "sup", "inf": "inf", "arg": "arg", "ker": "ker", "deg": "deg",
	"hom": "hom", "Pr": "Pr", "quad": " ", "qquad": " ", "enspace": " ",
	"thinspace": " ", "medspace": " ", "thickspace": " ", "bmod": "mod",
}

var onlyLetters = regexp.MustCompile(`^[A-Za-z]{2,}$`)

var mathWords = map[string]bool{"sin": true, "cos": true, "tan": true, "log": true, "ln": true, "exp": true, "lim": true, "max": true, "min": true, "mod": true}

func scriptTable(from, to string) map[rune]rune {
	a, b := []rune(from), []rune(to)
	m := make(map[rune]rune, len(a))
	for i := range a {
		m[a[i]] = b[i]
	}
	return m
}

var (
	superscripts = scriptTable("0123456789+-=()niabcdefghjklmoprtuvwxyz", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁿⁱᵃᵇᶜᵈᵉᶠᵍʰʲᵏˡᵐᵒᵖʳᵗᵘᵛʷˣʸᶻ")
	subscripts   = scriptTable("0123456789+-=()aehijklmnoprstuvx", "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ")
)

func isASCIILetter(r rune) bool { return r >= 'a' && r <= 'z' || r >= 'A' && r <= 'Z' }

var (
	mathSize      = regexp.MustCompile("^(left|right|[bB]igg?[lrm]?)$")
	mathDelimiter = regexp.MustCompile(`^([()[\]|]|\\([{}|]|[lr]?(angle|floor|ceil|brace|vert|Vert)\b))`)
	mathText      = regexp.MustCompile(`^\{([\pL\pM\pN .,;:!?'+=()/-]+)\}`)
	mathIndex     = regexp.MustCompile(`^\[([0-9]+)\]`)
	integerMath   = regexp.MustCompile(`^[0-9]+$`)
	equation      = regexp.MustCompile(`[=<>]|\\(ge|le|pi)\b`)
	mathGap       = regexp.MustCompile(`^[^.!?\n$]{0,120} (Radius von|Radius|größer als|kleiner als|gleich|gegen|radius of|greater than|less than|equal to|approaches|tends to) $`)
	blackboard    = map[string]string{"R": "ℝ", "C": "ℂ", "N": "ℕ", "Z": "ℤ", "Q": "ℚ", "P": "ℙ", "H": "ℍ"}
	mathSpaces    = strings.NewReplacer("⌊ ", "⌊", " ⌋", "⌋", "( ", "(", " )", ")", "[ ", "[", " ]", "]")
)

func nearbyEquation(parent ast.Node, source []byte) bool {
	t, ok := parent.LastChild().(*ast.Text)
	if !ok || !mathGap.Match(t.Segment.Value(source)) {
		return false
	}
	prior, ok := t.PreviousSibling().(*mathNode)
	return ok && equation.MatchString(prior.body)
}

var atomicOperand = regexp.MustCompile(`^([0-9]+|\pL[⁰¹²³⁴⁵⁶⁷⁸⁹₀-₉]*|∞)$`)

func mathOperand(v string) string {
	if atomicOperand.MatchString(v) {
		return v
	}
	return "(" + v + ")"
}

func mathScript(arg string, table map[rune]rune) string {
	var b strings.Builder
	for _, c := range arg {
		r, ok := table[c]
		if !ok {
			return ""
		}
		b.WriteRune(r)
	}
	return b.String()
}

type mathReader struct {
	rs []rune
	i  int
}

func (p *mathReader) peek() rune {
	if p.i >= len(p.rs) {
		return 0
	}
	return p.rs[p.i]
}
func (p *mathReader) spaces() {
	for unicode.IsSpace(p.peek()) {
		p.i++
	}
}
func (p *mathReader) word() string {
	start := p.i
	for isASCIILetter(p.peek()) {
		p.i++
	}
	return string(p.rs[start:p.i])
}
func (p *mathReader) arg(depth int, single bool) string {
	p.spaces()
	c := p.peek()
	if c == '{' {
		p.i++
		return p.parse(depth + 1)
	}
	if single {
		if c == '\\' {
			p.i++
			return mathCommands[p.word()]
		}
		if unicode.IsLetter(c) || unicode.IsNumber(c) {
			p.i++
			return string(c)
		}
	}
	return ""
}

func (p *mathReader) appendSymbol(out *strings.Builder, v string, named bool) {
	prev, _ := utf8.DecodeLastRuneInString(out.String())
	if named && (unicode.IsLetter(prev) || unicode.IsNumber(prev)) {
		out.WriteByte(' ')
	}
	out.WriteString(v)
	if named && (unicode.IsLetter(p.peek()) || unicode.IsNumber(p.peek()) || p.peek() == '\\') {
		out.WriteByte(' ')
	}
}

// Each nested argument consumes the same cursor. Empty results reject the span.
func (p *mathReader) parse(depth int) string {
	if depth > 16 {
		return ""
	}
	var out strings.Builder
	for p.i < len(p.rs) && p.peek() != '}' {
		c := p.peek()
		p.i++
		switch {
		case c == '\\':
			name := p.word()
			switch name {
			case "":
				esc := p.peek()
				p.i++
				switch {
				case esc == '!':
				case esc == '|':
					out.WriteRune('‖')
				case strings.ContainsRune(",;: ", esc):
					out.WriteByte(' ')
				case strings.ContainsRune("%{}", esc):
					out.WriteRune(esc)
				default:
					return ""
				}
			case "text", "operatorname", "mathrm":
				p.spaces()
				text := mathText.FindStringSubmatch(string(p.rs[p.i:]))
				if text == nil {
					return ""
				}
				p.i += utf8.RuneCountInString(text[0])
				p.appendSymbol(&out, text[1], name == "operatorname")
			case "sqrt":
				p.spaces()
				root := "√"
				if m := mathIndex.FindStringSubmatch(string(p.rs[p.i:])); m != nil {
					p.i += len(m[0])
					switch m[1] {
					case "2":
					case "3":
						root = "∛"
					case "4":
						root = "∜"
					default:
						root = "root[" + m[1] + "]"
					}
				}
				arg := p.arg(depth, false)
				if arg == "" {
					return ""
				}
				out.WriteString(root + "(" + arg + ")")
			case "frac", "tfrac", "dfrac", "binom":
				a, b := p.arg(depth, false), p.arg(depth, false)
				if a == "" || b == "" {
					return ""
				}
				if name == "binom" {
					out.WriteString("C(" + a + ", " + b + ")")
					continue
				}
				prefix := strings.TrimSpace(out.String())
				if integerMath.MatchString(a) && integerMath.MatchString(b) && len(prefix) > 0 && isDigit(prefix[len(prefix)-1]) {
					return ""
				}
				out.WriteString("(" + mathOperand(a) + "/" + mathOperand(b) + ")")
			case "xrightarrow", "xleftarrow", "mathbb":
				label := p.arg(depth, false)
				if label == "" {
					return ""
				}
				if name == "mathbb" {
					v := blackboard[label]
					if v == "" {
						return ""
					}
					out.WriteString(v)
				} else if name == "xrightarrow" {
					out.WriteString("—[" + label + "]→")
				} else {
					out.WriteString("←[" + label + "]—")
				}
			default:
				if mathSize.MatchString(name) {
					p.spaces()
					if !mathDelimiter.MatchString(string(p.rs[p.i:])) {
						return ""
					}
				} else if v, ok := mathCommands[name]; ok {
					p.appendSymbol(&out, v, onlyLetters.MatchString(v))
				} else {
					return ""
				}
			}
		case c == '^' || c == '_':
			prefix := strings.TrimRightFunc(out.String(), unicode.IsSpace)
			arg := p.arg(depth, true)
			if prefix == "" || arg == "" {
				return ""
			}
			if len(prefix) < out.Len() {
				out.Reset()
				out.WriteString(prefix)
			}
			last, _ := utf8.DecodeLastRuneInString(prefix)
			if c == '^' && (arg == "∘" || arg == "′") {
				if arg == "∘" {
					out.WriteRune('°')
				} else {
					out.WriteRune('′')
				}
				continue
			}
			table := superscripts
			if c == '_' {
				table = subscripts
				if strings.HasSuffix(prefix, "lim") {
					out.WriteString("(" + arg + ")")
					continue
				}
				if strings.ContainsRune("∫∬∭∮∑∏⋃⋂", last) {
					save := p.i
					p.spaces()
					if p.peek() == '^' {
						p.i++
						upper := p.arg(depth, true)
						if upper == "" {
							return ""
						}
						lo, hi := mathScript(arg, subscripts), mathScript(upper, superscripts)
						if last == '∑' && lo != "" && hi != "" {
							out.WriteString(lo + hi)
						} else {
							out.WriteString("[" + arg + ", " + upper + "]")
						}
						continue
					}
					p.i = save
				}
			}
			if v := mathScript(arg, table); v != "" {
				out.WriteString(v)
			} else {
				out.WriteString(string(c) + "(" + arg + ")")
			}
		case c == '{' && p.i >= 2 && p.i+2 < len(p.rs) && p.peek() == ',' && p.rs[p.i+1] == '}' && p.rs[p.i-2] >= '0' && p.rs[p.i-2] <= '9' && p.rs[p.i+2] >= '0' && p.rs[p.i+2] <= '9':
			out.WriteRune(',')
			p.i += 2
		case unicode.IsLetter(c):
			start := p.i - 1
			for unicode.IsLetter(p.peek()) {
				p.i++
			}
			word := string(p.rs[start:p.i])
			if p.i-start > 2 && !mathWords[word] {
				return ""
			}
			out.WriteString(word)
		case unicode.IsSpace(c) || unicode.IsNumber(c) || strings.ContainsRune("*+-=<>()[].,;:/|!'?∞≤≥≠±×÷·→∈∫∑−", c):
			out.WriteRune(c)
		default:
			return ""
		}
	}
	if depth > 0 {
		if p.peek() != '}' {
			return ""
		}
		p.i++
	} else if p.i != len(p.rs) {
		return ""
	}
	return mathSpaces.Replace(strings.Join(strings.Fields(out.String()), " "))
}

var mathEnvironment = regexp.MustCompile(`(?s)^\s*\\begin\{(aligned|matrix|pmatrix|bmatrix)\}(.*)\\end\{([a-z]+)\}\s*$`)

func mathRows(kind, contents string) (string, bool) {
	if strings.Contains(contents, `\begin`) {
		return "", false
	}
	var rows []string
	width := 0
	for _, row := range strings.Split(contents, `\\`) {
		if len(rows) > 0 && strings.HasPrefix(strings.TrimSpace(row), "[") {
			return "", false
		}
		if kind == "aligned" {
			value, ok := convertMath(strings.ReplaceAll(row, "&", " "), false)
			if !ok {
				return "", false
			}
			rows = append(rows, value)
			continue
		}
		cells := strings.Split(row, "&")
		if width != 0 && width != len(cells) {
			return "", false
		}
		width = len(cells)
		for i, cell := range cells {
			value, ok := convertMath(cell, false)
			if !ok || strings.ContainsAny(value, ",;") {
				return "", false
			}
			cells[i] = value
		}
		rows = append(rows, strings.Join(cells, ", "))
	}
	matrix := strings.Join(rows, "; ")
	if mathTag.MatchString(matrix) {
		return "", false
	}
	if kind == "aligned" {
		return matrix, true
	}
	if kind == "pmatrix" {
		return "(" + matrix + ")", true
	}
	return "[" + matrix + "]", true
}

func convertMath(body string, dollar bool) (string, bool) {
	if len(body) > maxMathBytes || mathTag.MatchString(body) || dollar && strings.Trim(strings.TrimSpace(body), "0123456789.,") == "" {
		return "", false
	}
	if m := mathEnvironment.FindStringSubmatch(body); m != nil {
		if m[1] != m[3] {
			return "", false
		}
		return mathRows(m[1], m[2])
	}
	p := mathReader{rs: []rune(body)}
	v := p.parse(0)
	return v, v != "" && !mathTag.MatchString(v)
}

var calloutMarker = regexp.MustCompile(`^\[!(?i:(NOTE|TIP|IMPORTANT|WARNING|CAUTION))\]`)

// aiDraftTransformer merges adjacent prose text segments, so that a URL or a
// source marker split at tokenizer boundaries is scanned as one run, and turns
// GitHub callout markers at the start of a quote into a readable label.
type aiDraftTransformer struct{}

func (aiDraftTransformer) Transform(doc *ast.Document, reader gmtext.Reader, _ gmparser.Context) {
	source := reader.Source()
	_ = ast.Walk(doc, func(n ast.Node, enter bool) (ast.WalkStatus, error) {
		if !enter || n.Kind() == ast.KindCodeSpan {
			return ast.WalkContinue, nil
		}
		for c := n.FirstChild(); c != nil; {
			a, ok := c.(*ast.Text)
			b, next := c.NextSibling().(*ast.Text)
			if ok && next && !a.IsRaw() && !b.IsRaw() && !a.SoftLineBreak() && !a.HardLineBreak() &&
				a.Segment.Stop == b.Segment.Start && a.Segment.Padding == 0 && b.Segment.Padding == 0 {
				a.Segment = a.Segment.WithStop(b.Segment.Stop)
				a.SetSoftLineBreak(b.SoftLineBreak())
				a.SetHardLineBreak(b.HardLineBreak())
				n.RemoveChild(n, b)
				continue
			}
			c = c.NextSibling()
		}
		return ast.WalkContinue, nil
	})
	_ = ast.Walk(doc, func(n ast.Node, enter bool) (ast.WalkStatus, error) {
		if !enter || n.Kind() != ast.KindBlockquote {
			return ast.WalkContinue, nil
		}
		paragraph, ok := n.FirstChild().(*ast.Paragraph)
		if !ok {
			return ast.WalkContinue, nil
		}
		text, ok := paragraph.FirstChild().(*ast.Text)
		if !ok {
			return ast.WalkContinue, nil
		}
		value := text.Segment.Value(source)
		match := calloutMarker.FindSubmatchIndex(value)
		if match == nil {
			return ast.WalkContinue, nil
		}
		kind := strings.ToLower(string(value[match[2]:match[3]]))
		label := strings.ToUpper(kind[:1]) + kind[1:] + ":"
		rest := match[1]
		for rest < len(value) && (value[rest] == ' ' || value[rest] == '\t') {
			rest++
		}
		if rest < len(value) {
			text.Segment = text.Segment.WithStart(text.Segment.Start + rest)
			paragraph.InsertBefore(paragraph, text, ast.NewString([]byte(label+" ")))
		} else if rest == len(value) {
			if text.SoftLineBreak() || text.HardLineBreak() {
				label += " "
			}
			paragraph.ReplaceChild(paragraph, text, ast.NewString([]byte(label)))
		}
		return ast.WalkContinue, nil
	})
}

// tableSource remembers paragraph lines before the table transformer slices
// them, so that a malformed table can be reproduced verbatim.
type tableSource struct {
	lines map[int]tableLine
}

type tableLine struct {
	segments []gmtext.Segment
	index    int
}

func (s *tableSource) Transform(node *ast.Paragraph, reader gmtext.Reader, _ gmparser.Context) {
	lines := node.Lines()
	if lines.Len() < 2 || len(s.lines) > 8192 {
		return
	}
	segments := make([]gmtext.Segment, lines.Len())
	pipe := false
	for i := range segments {
		segments[i] = lines.At(i)
		pipe = pipe || bytes.IndexByte(segments[i].Value(reader.Source()), '|') >= 0
	}
	if !pipe {
		return
	}
	for i, segment := range segments {
		s.lines[segment.Start] = tableLine{segments, i}
	}
}

// A row with padded or truncated cells does not match its header. Goldmark
// pads missing cells without a source segment and drops surplus cells.
func malformedTable(n *ext.Table, source []byte) bool {
	for row := n.FirstChild(); row != nil; row = row.NextSibling() {
		var last gmtext.Segment
		found := false
		for cell := row.FirstChild(); cell != nil; cell = cell.NextSibling() {
			if cell.Lines().Len() == 0 {
				return true
			}
			last, found = cell.Lines().At(0), true
		}
		if !found {
			continue
		}
		rest := source[last.Stop:]
		if end := bytes.IndexByte(rest, '\n'); end >= 0 {
			rest = rest[:end]
		}
		rest = bytes.Trim(rest, " \t")
		if len(rest) > 1 || len(rest) == 1 && rest[0] != '|' {
			return true
		}
	}
	return false
}

func (r *renderer) verbatimTable(n *ext.Table) (fragment, bool) {
	header := n.FirstChild()
	if header == nil || r.tables == nil {
		return fragment{}, false
	}
	ref, ok := r.tables.lines[header.Pos()]
	count := n.ChildCount() + 1 // The delimiter row follows the header.
	if !ok || ref.index+count > len(ref.segments) {
		return fragment{}, false
	}
	var lines []fragment
	for i, segment := range ref.segments[ref.index : ref.index+count] {
		if i > 0 {
			lines = append(lines, wrap("br", fragment{text: "\n"}))
		}
		lines = append(lines, literal(strings.TrimRight(string(segment.Value(r.source)), "\n")))
	}
	return wrap("p", join(lines, "")), true
}

func tableAlignment(n *ext.Table, column int) string {
	if column < len(n.Alignments) {
		switch n.Alignments[column] {
		case ext.AlignRight:
			return "right"
		case ext.AlignCenter:
			return "center"
		}
	}
	return "left"
}

// Inline styles for email tables come from this fixed allowlist only.
const emailTableStyle = "border-collapse:collapse"

func emailCellStyle(align string) string {
	return "border:1px solid #d0d7de;padding:6px 10px;text-align:" + align
}

// draftCode renders native chat code. A content triple fence cannot be
// delimited, so block code falls back to indented source lines.
func (r *renderer) draftCode(p fragment, value string, block bool) (fragment, error) {
	if strings.Contains(value, "```") {
		if block {
			lines := strings.Split(value, "\n")
			for i := range lines {
				lines[i] = "    " + lines[i]
			}
			p.text = strings.Join(lines, "\n")
		}
		return p, r.warn("FORMAT_AS_TEXT")
	}
	switch {
	case block:
		p.text = "```\n" + value + "\n```"
	case !strings.Contains(value, "`") && r.target != Viber:
		p.text = "`" + value + "`"
	case strings.TrimSpace(value) == "" || strings.HasPrefix(value, "`") || strings.HasSuffix(value, "`"):
		return p, r.warn("FORMAT_AS_TEXT")
	default:
		p.text = "```" + value + "```"
	}
	return p, nil
}

var trackingKeys = map[string]bool{
	"utm_source": true, "utm_medium": true, "utm_campaign": true, "utm_term": true, "utm_content": true,
	"utm_id": true, "utm_name": true, "utm_source_platform": true, "utm_creative_format": true,
	"utm_marketing_tactic": true,
}

var ordinaryKey = regexp.MustCompile(`^[A-Za-z0-9._\[\]-]+$`)

var credentialKeys = map[string]bool{
	"jwt": true, "code": true, "state": true, "sid": true,
	"se": true, "sp": true, "sv": true, "sr": true, "st": true, "skoid": true, "ske": true,
}

func credentialKey(key string) bool {
	for _, prefix := range []string{"x-amz-", "x-goog-", "x-oss-", "x-cos-", "x-ms-"} {
		if strings.HasPrefix(key, prefix) {
			return true
		}
	}
	for _, part := range []string{"sig", "token", "auth", "key", "secret", "credential", "hmac", "policy", "expires", "password", "session", "nonce", "hash"} {
		if strings.Contains(key, part) {
			return true
		}
	}
	return credentialKeys[key]
}

// stripTracking removes known campaign parameters from an HTTP URL. It keeps
// the order and encoding of every other parameter and the fragment. A URL with
// credential-like parameters or an unrecognized query format stays unchanged.
func stripTracking(href string) string {
	scheme, _, ok := strings.Cut(href, "://")
	if !ok || !strings.EqualFold(scheme, "http") && !strings.EqualFold(scheme, "https") {
		return href
	}
	base, fragment, hasFragment := strings.Cut(href, "#")
	path, query, hasQuery := strings.Cut(base, "?")
	if !hasQuery || query == "" || len(href) > 4096 || strings.Count(query, "&") >= 256 {
		return href
	}
	if _, err := url.PathUnescape(href); err != nil || strings.Contains(query, ";") {
		return href
	}
	var kept []string
	removed := false
	for _, part := range strings.Split(query, "&") {
		key, value, _ := strings.Cut(part, "=")
		if !ordinaryKey.MatchString(key) || strings.Contains(value, "=") {
			return href
		}
		key = strings.ToLower(key)
		if credentialKey(key) {
			return href
		}
		if trackingKeys[key] {
			removed = true
			continue
		}
		kept = append(kept, part)
	}
	if !removed {
		return href
	}
	out := path
	if len(kept) > 0 {
		out += "?" + strings.Join(kept, "&")
	}
	if hasFragment {
		out += "#" + fragment
	}
	return out
}

var (
	bareURL        = regexp.MustCompile(`\b[Hh][Tt][Tt][Pp][Ss]?://[^\s<>"` + "`" + `]+`)
	sourceMarker   = regexp.MustCompile(`【([0-9]{1,6})(?::[0-9]{1,6})?†[^】\n]{0,200}】`)
	listItemNumber = regexp.MustCompile(`^([0-9]{1,9})[.)]`)
)

// trimURL removes trailing sentence punctuation and closing brackets that
// have no opening counterpart inside the URL.
func trimURL(u string) string {
	excess := map[byte]int{
		')': strings.Count(u, ")") - strings.Count(u, "("),
		']': strings.Count(u, "]") - strings.Count(u, "["),
		'}': strings.Count(u, "}") - strings.Count(u, "{"),
	}
	for u != "" {
		last := u[len(u)-1]
		if excess[last] > 0 {
			excess[last]--
		} else if !strings.ContainsRune(".,:;!?'", rune(last)) {
			break
		}
		u = u[:len(u)-1]
	}
	return u
}

// draftText renders prose with legacy source markers as [n], tracking
// parameters removed from bare URLs and, for email, bare URLs as links.
func (r *renderer) draftText(value string) (fragment, error) {
	value = sourceMarker.ReplaceAllString(value, "[$1]")
	matches := bareURL.FindAllStringIndex(value, -1)
	if matches == nil {
		return literal(value), nil
	}
	var parts []fragment
	start := 0
	for _, m := range matches {
		href := trimURL(value[m[0]:m[1]])
		if !allowedDestination(normalizeDestination(href)) {
			continue
		}
		cleaned := stripTracking(href)
		parts = append(parts, literal(value[start:m[0]]))
		if r.target == Email {
			link, err := r.link(literal(cleaned), cleaned)
			if err != nil {
				return fragment{}, err
			}
			parts = append(parts, link)
		} else {
			parts = append(parts, literal(cleaned))
		}
		start = m[0] + len(href)
	}
	parts = append(parts, literal(value[start:]))
	return join(parts, ""), nil
}

// sourceItemNumber reads the number authored before an ordered list item.
func sourceItemNumber(item ast.Node, source []byte) (int, bool) {
	start := item.Pos()
	if start < 0 || start >= len(source) {
		return 0, false
	}
	m := listItemNumber.FindSubmatch(source[start:])
	if m == nil {
		return 0, false
	}
	number, err := strconv.Atoi(string(m[1]))
	return number, err == nil
}

// Collapse "([label](url))" when the plain rendering already parenthesizes
// the destination. Other parentheses are authored grouping and stay.
func flattenLinkParentheses(parts []fragment) {
	for i := 0; i+2 < len(parts); i++ {
		if parts[i+1].displaySuffix && strings.HasSuffix(parts[i].text, "(") && strings.HasPrefix(parts[i+2].text, ")") {
			before := strings.TrimSuffix(parts[i].text, "(")
			prev, _ := utf8.DecodeLastRuneInString(before)
			if before != "" && !unicode.IsSpace(prev) {
				continue
			}
			parts[i].text = before
			parts[i+2].text = strings.TrimPrefix(parts[i+2].text, ")")
		}
	}
}
