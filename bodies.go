package mdto

// MessageBody is one provider's JSON-serializable request content.
type MessageBody interface{ messageBody() }

// WhatsAppBody contains a Cloud API text message, excluding recipient details.
type WhatsAppBody struct {
	MessagingProduct string       `json:"messaging_product"`
	Type             string       `json:"type"`
	Text             WhatsAppText `json:"text"`
}

// WhatsAppText is text content and its link-preview setting.
type WhatsAppText struct {
	Body       string `json:"body"`
	PreviewURL bool   `json:"preview_url"`
}

func (WhatsAppBody) messageBody() {}

// GoogleChatBody is a Chat message with an explicit markup syntax.
type GoogleChatBody struct {
	Text         string `json:"text"`
	MarkupSyntax string `json:"markupSyntax"`
}

func (GoogleChatBody) messageBody() {}

// ViberBody is the text portion of a Viber Bot API request.
type ViberBody struct {
	Type string `json:"type"`
	Text string `json:"text"`
}

func (ViberBody) messageBody() {}

// ThreemaBody contains the text field for a Basic Gateway request.
type ThreemaBody struct {
	Text string `json:"text"`
}

func (ThreemaBody) messageBody() {}

// TeamsBody contains Microsoft Graph chat body content.
type TeamsBody struct {
	Body TeamsContent `json:"body"`
}

// TeamsContent contains HTML for a Microsoft Graph item body.
type TeamsContent struct {
	ContentType string `json:"contentType"`
	Content     string `json:"content"`
}

func (TeamsBody) messageBody() {}

// DiscordBody contains escaped content and the allowed-mentions setting.
type DiscordBody struct {
	Content         string          `json:"content"`
	AllowedMentions AllowedMentions `json:"allowed_mentions"`
}

// AllowedMentions controls which Discord mentions may be parsed.
type AllowedMentions struct {
	Parse []string `json:"parse"`
}

func (DiscordBody) messageBody() {}

// SlackBody contains Slack Block Kit message content.
type SlackBody struct {
	// Text is the escaped notification and accessibility fallback for this part.
	Text string `json:"text"`
	// Mrkdwn controls markup interpretation of the top-level fallback text.
	Mrkdwn bool         `json:"mrkdwn"`
	Blocks []SlackBlock `json:"blocks"`
}

func (SlackBody) messageBody() {}

// SlackBlock is a rich-text block with nested elements.
type SlackBlock struct {
	Type     string         `json:"type"`
	Elements []SlackElement `json:"elements"`
}

// SlackElement is a rich-text section, quote, list, preformatted block or inline span.
type SlackElement struct {
	Type     string         `json:"type"`
	Elements []SlackElement `json:"elements,omitempty"`
	Text     string         `json:"text,omitempty"`
	URL      string         `json:"url,omitempty"`
	Style    SlackStyle     `json:"style,omitempty"` // A text style object for spans, or "ordered"/"bullet" for lists.
	Indent   int            `json:"indent,omitempty"`
	Offset   int            `json:"offset,omitempty"`
}

func (TelegramBody) messageBody() {}

// SlackStyle is either a rich text span style or a list style.
type SlackStyle interface{ slackStyle() }

// SlackTextStyle names the active styles of an inline span.
type SlackTextStyle map[string]bool

func (SlackTextStyle) slackStyle() {}

// SlackListStyle is "ordered" or "bullet".
type SlackListStyle string

func (SlackListStyle) slackStyle() {}
