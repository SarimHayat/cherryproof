from typing import Literal

ErrorCode = Literal[
    "empty_file",
    "unsupported_format",
    "corrupted",
    "password_protected",
    "too_many_pages",
    "needs_ocr",
    "no_text",
    "no_such_page",
]


class DocumentError(Exception):
    """A document that cannot be read. The code says why; the app decides how to word it."""

    def __init__(self, code: ErrorCode):
        super().__init__(code)
        self.code: ErrorCode = code

    def __reduce__(self):  # lets the error travel between processes
        return (DocumentError, (self.code,))
