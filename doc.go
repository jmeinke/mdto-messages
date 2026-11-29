// Package mdto converts Markdown into drafts for messaging apps and message
// bodies for their APIs. Conversion runs locally. The caller supplies transport,
// authentication, recipients and clipboard access.
//
// Use [Convert] for a draft. Supported targets are [WhatsApp], [GoogleChat],
// [Slack], [Telegram], [Discord], [Threema], [Viber], [Teams], [Signal],
// [Plaintext], [HTML] and [Email]. [Result.Text] contains the text draft.
// HTML-capable targets also provide a fragment in [Result.HTML].
//
// Use [ToMessages] to build message bodies for WhatsApp, Google Chat, Slack,
// Telegram, Discord, Threema, Viber and Teams. Some targets split long input.
// Send the bodies in [Batch.Messages] in order. Inspect the concrete body
// type to access fields such as [TelegramBody.Entities] and [SlackBody.Blocks].
//
// [ConvertWith] and [ToMessagesWith] accept [Options] to change the
// formatting policy or input budget in UTF-16 units. Inspect the result's
// diagnostics for details about recognized formatting losses. [Strict]
// rejects those conversions with [ErrLoss].
//
// Test errors with [errors.Is], for example:
//
//	_, err := mdto.ConvertWith("hello", mdto.Plaintext, mdto.Options{MaxInputLength: 4})
//	if errors.Is(err, mdto.ErrLimit) {
//		// Ask for a shorter input.
//	}
//
// [ErrInvalidInput] identifies invalid input or options. [ErrUnknownTarget]
// identifies an unsupported target.
package mdto
