import asyncio
import json
import os
import sys
from asyncio.subprocess import DEVNULL, PIPE
from collections.abc import Sequence

from faultline.extraction.text_extractor import ExtractionCrashed, TextExtractor, UnreadableFile
from faultline.models.document import FailureReason

CHILD = (sys.executable, "-m", "faultline.extraction.child")
# The child reads files from strangers, so it gets none of our addresses and passwords.
CHILD_VARIABLES = ("PATH", "SYSTEMROOT", "TEMP", "TMP", "LANG")


class ProcessTextExtractor(TextExtractor):
    """Reads each file in a process of its own, which can be stopped from outside."""

    def __init__(self, time_limit_seconds: float = 120, command: Sequence[str] = CHILD) -> None:
        self.time_limit_seconds = time_limit_seconds
        self.command = command

    async def extract(self, content: bytes) -> str:
        environment = {name: os.environ[name] for name in CHILD_VARIABLES if name in os.environ}
        process = await asyncio.create_subprocess_exec(
            *self.command, stdin=PIPE, stdout=PIPE, stderr=DEVNULL, env=environment
        )
        try:
            async with asyncio.timeout(self.time_limit_seconds):
                output = (await process.communicate(content))[0]
        except TimeoutError:
            raise ExtractionCrashed("Reading the file took too long") from None
        finally:
            if process.returncode is None:
                process.kill()
                await process.wait()

        if process.returncode != 0:
            raise ExtractionCrashed(f"The reader stopped with code {process.returncode}")
        answer = json.loads(output)
        if "problem" in answer:
            raise UnreadableFile(FailureReason(answer["problem"]))
        return answer["text"]
