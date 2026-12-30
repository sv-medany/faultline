"""Runs as a process of its own: reads a file from stdin and writes JSON to stdout."""

import io
import json
import sys

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from faultline.extraction.text_extractor import UnreadableFile
from faultline.models.document import FailureReason

MEMORY_LIMIT_BYTES = 2 * 1024**3


def limit_memory() -> None:
    # Windows has no such limit. The time limit still applies there.
    if sys.platform != "win32":
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES))


def read_pdf(content: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(content))
        if reader.is_encrypted and not reader.decrypt(""):
            raise UnreadableFile(FailureReason.NEEDS_PASSWORD)
        text = "\n\n".join(page.extract_text() for page in reader.pages)
    except PyPdfError as error:
        raise UnreadableFile(FailureReason.DAMAGED) from error
    if not text.strip():
        raise UnreadableFile(FailureReason.NO_TEXT_IN_PDF)
    return text


def read_text(content: bytes) -> str:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise UnreadableFile(FailureReason.NOT_SUPPORTED) from error
    if "\0" in text:
        raise UnreadableFile(FailureReason.NOT_SUPPORTED)
    if not text.strip():
        raise UnreadableFile(FailureReason.NO_TEXT)
    return text


def main() -> None:
    limit_memory()
    content = sys.stdin.buffer.read()
    try:
        # The content decides, because a name or a type can say anything.
        text = read_pdf(content) if content.startswith(b"%PDF-") else read_text(content)
        answer = {"text": text}
    except UnreadableFile as error:
        answer = {"problem": error.reason}
    sys.stdout.write(json.dumps(answer))


if __name__ == "__main__":
    main()
