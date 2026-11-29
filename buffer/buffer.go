// Package buffer collects UTF-8 chunks before converting a complete Markdown draft.
package buffer

import "github.com/jmeinke/mdto-messages"

// DraftBuffer collects UTF-8 chunks for a single conversion. A buffer has one owner.
type DraftBuffer struct {
	data   []byte
	closed bool
}

// Append adds a UTF-8 fragment, which may end within a Unicode scalar.
func (b *DraftBuffer) Append(chunk []byte) error {
	if b.closed {
		return mdto.ErrInvalidInput
	}
	if len(chunk) > 131072-len(b.data) {
		return mdto.ErrLimit
	}
	b.data = append(b.data, chunk...)
	return nil
}

// Finish converts all buffered bytes and closes the buffer.
func (b *DraftBuffer) Finish(target mdto.Target) (mdto.Result, error) {
	return b.FinishWith(target, mdto.Options{})
}

// FinishWith converts and closes the buffer using the supplied options.
func (b *DraftBuffer) FinishWith(target mdto.Target, options mdto.Options) (mdto.Result, error) {
	if b.closed {
		return mdto.Result{}, mdto.ErrInvalidInput
	}
	b.closed = true
	data := string(b.data)
	b.data = nil
	return mdto.ConvertWith(data, target, options)
}
