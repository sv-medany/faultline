from dataclasses import dataclass, field

from faultline.extraction.text_extractor import TextExtractor


@dataclass
class ScriptedExtractor(TextExtractor):
    text: str = "Check the token vault."
    problem: Exception | None = None
    seen: list[bytes] = field(default_factory=list)

    async def extract(self, content: bytes) -> str:
        self.seen.append(content)
        if self.problem:
            raise self.problem
        return self.text
