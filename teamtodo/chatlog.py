"""카카오톡 PC 대화 내보내기(.txt)를 메시지 목록으로 바꾼다."""
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Message:
    idx: int
    speaker: str
    at: datetime
    text: str


def parse_chat(text: str) -> list[Message]:
    return []
