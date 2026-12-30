"""Runs as a process of its own: reads a file from stdin and writes JSON to stdout."""

import io
import json
import sys

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from faultline.extraction.text_extractor import UnreadableFile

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
            raise UnreadableFile("This PDF needs a password")
        text = "\n\n".join(page.extract_text() for page in reader.pages)
    except PyPdfError as error:
        raise UnreadableFile("This PDF is damaged") from error
    if not text.strip():
        raise UnreadableFile("This PDF has no text in it. It may be a scan.")
    return text


def read_text(content: bytes) -> str:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise UnreadableFile("This type of file is not supported") from error
    if "\0" in text:
        raise UnreadableFile("This type of file is not supported")
    if not text.strip():
        raise UnreadableFile("This file has no text in it")
    return text


def main() -> None:
    limit_memory()
    content = sys.stdin.buffer.read()
    try:
        # The content decides, because a name or a type can say anything.
        text = read_pdf(content) if content.startswith(b"%PDF-") else read_text(content)
        answer = {"text": text}
    except UnreadableFile as error:
        answer = {"problem": str(error)}
    sys.stdout.write(json.dumps(answer))


if __name__ == "__main__":
    main()
