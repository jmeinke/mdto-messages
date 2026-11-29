package mdto

import (
	"errors"
	"fmt"
)

// Target identifies a supported output destination.
type Target string

// Supported destinations for Convert. ToMessages supports the eight chat APIs.
const (
	Plaintext  Target = "plaintext"
	HTML       Target = "html"
	Email      Target = "email"
	WhatsApp   Target = "whatsapp"
	GoogleChat Target = "google-chat"
	Slack      Target = "slack"
	Telegram   Target = "telegram"
	Discord    Target = "discord"
	Threema    Target = "threema"
	Viber      Target = "viber"
	Teams      Target = "teams"
	Signal     Target = "signal"
)

// Policy controls spacing and how representational loss is handled.
type Policy string

const (
	// Readable separates blocks with a blank line.
	Readable Policy = "readable"
	// Compact uses a single line break between blocks.
	Compact Policy = "compact"
	// Strict rejects conversion when a diagnostic is emitted.
	Strict Policy = "strict"
)

// Options controls a single conversion. Zero values select the defaults.
type Options struct {
	Policy Policy
	// MaxInputLength limits UTF-16 units; the default is 32768, the maximum 131072.
	MaxInputLength int
}

// Errors returned by conversion functions can be tested with errors.Is.
var (
	ErrLimit         = errors.New("LIMIT: conversion exceeds a resource limit")
	ErrInvalidInput  = errors.New("INVALID_INPUT: invalid Markdown or conversion options")
	ErrUnknownTarget = errors.New("UNKNOWN_TARGET: unsupported destination")
	ErrLoss          = errors.New("LOSS: strict conversion would lose formatting or content")
)

// Result contains a rendered draft and its conversion diagnostics.
type Result struct {
	Format      string       `json:"format"`
	Diagnostics []Diagnostic `json:"diagnostics"`
	Target      Target       `json:"target"`
	Text        string       `json:"text"`
	HTML        *string      `json:"html,omitempty"`
}

func oneOptions(args []Options) (Options, error) {
	if len(args) > 1 {
		return Options{}, fmt.Errorf("%w: supply at most one Options value", ErrInvalidInput)
	}
	var opts Options
	if len(args) > 0 {
		opts = args[0]
	}
	switch opts.Policy {
	case "", Readable, Compact, Strict:
	default:
		return Options{}, fmt.Errorf("%w: policy must be readable, compact or strict", ErrInvalidInput)
	}
	if opts.MaxInputLength == 0 {
		opts.MaxInputLength = 32768
	}
	if opts.MaxInputLength < 1 || opts.MaxInputLength > 131072 {
		return Options{}, fmt.Errorf("%w: MaxInputLength must be 1 to 131072 UTF-16 units", ErrInvalidInput)
	}
	return opts, nil
}

func notices(codes []string) []Diagnostic {
	result := make([]Diagnostic, 0, len(codes))
	for _, code := range codes {
		info, _ := Describe(code)
		result = append(result, info)
	}
	return result
}

func codes(list []Diagnostic) []string {
	out := make([]string, 0, len(list))
	for _, n := range list {
		out = append(out, n.Code)
	}
	return out
}
