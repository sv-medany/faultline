import sys
import time

import pytest
from support.pdf_files import empty_pdf, locked_pdf, pdf_with

from faultline.extraction.process_text_extractor import ProcessTextExtractor
from faultline.extraction.text_extractor import ExtractionCrashed, UnreadableFile
from faultline.models.document import FailureReason


@pytest.fixture
def extractor():
    return ProcessTextExtractor()


async def test_the_text_of_a_pdf_is_read(extractor):
    assert "Check the token vault" in await extractor.extract(pdf_with("Check the token vault"))


async def test_a_text_file_comes_back_as_it_is(extractor):
    text = "# الدفع\nCheck the token vault."

    assert await extractor.extract(text.encode()) == text


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        (locked_pdf("1234"), FailureReason.NEEDS_PASSWORD),
        (b"%PDF-1.4 this is not really a PDF", FailureReason.DAMAGED),
        (empty_pdf(), FailureReason.NO_TEXT_IN_PDF),
        (b"\x89PNG\r\n\x1a\n\x00\x00", FailureReason.NOT_SUPPORTED),
        (b"  \n ", FailureReason.NO_TEXT),
    ],
)
async def test_a_file_that_nobody_can_read_says_why(extractor, content, reason):
    with pytest.raises(UnreadableFile) as error:
        await extractor.extract(content)

    assert error.value.reason is reason


async def test_a_reader_that_never_finishes_is_stopped():
    forever = (sys.executable, "-c", "while True: pass")
    extractor = ProcessTextExtractor(time_limit_seconds=0.5, command=forever)

    started = time.monotonic()
    with pytest.raises(ExtractionCrashed, match="too long"):
        await extractor.extract(b"hello")

    assert time.monotonic() - started < 5


async def test_a_reader_that_dies_does_not_take_the_worker_with_it():
    dying = (sys.executable, "-c", "import os; os.abort()")

    with pytest.raises(ExtractionCrashed, match="stopped with code"):
        await ProcessTextExtractor(command=dying).extract(b"hello")


async def test_the_reader_cannot_see_our_passwords(monkeypatch):
    monkeypatch.setenv("FAULTLINE_S3_SECRET_KEY", "very-secret")
    spy = (sys.executable, "-c", "import os, json; print(json.dumps({'text': str(os.environ)}))")

    assert "very-secret" not in await ProcessTextExtractor(command=spy).extract(b"hello")
