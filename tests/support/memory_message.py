from dataclasses import dataclass, field
from typing import Any

from faultline.messaging.incoming_message import IncomingMessage


@dataclass
class MemoryMessage(IncomingMessage):
    content: dict[str, Any] = field(default_factory=dict)
    answers: list[str] = field(default_factory=list)

    def payload(self) -> dict[str, Any]:
        return self.content

    async def ack(self) -> None:
        self.answers.append("ack")

    async def dead_letter(self) -> None:
        self.answers.append("dead_letter")
