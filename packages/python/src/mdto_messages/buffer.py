from .core import ConversionError, Result, convert
from .types import Policy, Target


class DraftBuffer:
    """Single-consumer UTF-8 buffer. Finish once to convert the complete draft."""

    def __init__(self):
        self._data = bytearray()
        self._closed = False

    def append(self, chunk: bytes) -> None:
        if self._closed or not isinstance(chunk, bytes):
            raise ConversionError("INVALID_INPUT")
        if len(self._data) + len(chunk) > 131072:
            raise ConversionError("LIMIT")
        self._data.extend(chunk)

    def finish(
        self,
        target: Target = "plaintext",
        *,
        policy: Policy = "readable",
    ) -> Result:
        if self._closed:
            raise ConversionError("INVALID_INPUT")
        self._closed = True
        try:
            text = self._data.decode("utf-8")
        except UnicodeDecodeError:
            raise ConversionError("INVALID_INPUT") from None
        finally:
            self._data.clear()
        return convert(text, target, policy=policy)
