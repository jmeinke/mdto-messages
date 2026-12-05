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

// TableMode selects how [ConvertWith] renders Markdown tables.
type TableMode string

const (
	// TableAuto keeps the destination's native table rendering (the default).
	TableAuto TableMode = "auto"
	// TableCards renders every row as labeled fields, also for HTML targets.
	TableCards TableMode = "cards"
	// TableCode renders pipe-separated columns as a code block.
	TableCode TableMode = "code"
)

// Options controls a single conversion. Zero values select the defaults.
type Options struct {
	Policy Policy
	// MaxInputLength limits UTF-16 units; the default is 32768, the maximum 131072.
	MaxInputLength int
	// AIDraft opts into cleanups for drafts written by language models: simple
	// math, legacy citations, tracking parameters, native chat code fences,
	// source list numbers, quote prefixes and callouts. Only [ConvertWith]
	// supports it; [ToMessagesWith] rejects it with [ErrInvalidInput].
	AIDraft bool `json:"aiDraft,omitempty"`
	// TableMode selects table rendering. Only [ConvertWith] supports values
	// other than [TableAuto]; [ToMessagesWith] rejects them with [ErrInvalidInput].
	TableMode TableMode `json:"tableMode,omitempty"`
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
	// HasTable reports a parsed Markdown table. It is set only when the
	// conversion opted into AIDraft or a TableMode other than TableAuto.
	HasTable bool `json:"hasTable,omitempty"`
}

func (opts Options) validated() (Options, error) {
	switch opts.Policy {
	case "", Readable, Compact, Strict:
	default:
		return Options{}, fmt.Errorf("%w: policy must be readable, compact or strict", ErrInvalidInput)
	}
	switch opts.TableMode {
	case "":
		opts.TableMode = TableAuto
	case TableAuto, TableCards, TableCode:
	default:
		return Options{}, fmt.Errorf("%w: TableMode must be auto, cards or code", ErrInvalidInput)
	}
	if opts.MaxInputLength == 0 {
		opts.MaxInputLength = 32768
	}
	if opts.MaxInputLength < 1 || opts.MaxInputLength > 131072 {
		return Options{}, fmt.Errorf("%w: MaxInputLength must be 1 to 131072 UTF-16 units", ErrInvalidInput)
	}
	return opts, nil
}

// enhanced reports an opt-in into draft enhancements that change table text.
func (opts Options) enhanced() bool {
	return opts.AIDraft || opts.TableMode != "" && opts.TableMode != TableAuto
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
