"""LLM(또는 규칙 기반 추출)이 낸 할 일 항목을 검증한다."""
from collections import Counter
from dataclasses import dataclass, field
from datetime import date

from teamtodo.chatlog import Message


@dataclass(frozen=True)
class Member:
    name: str
    aliases: tuple[str, ...] = ()
    email: str | None = None


@dataclass
class Task:
    id: str
    who: str
    title: str
    start: date
    due: date | None = None
    deps: list[str] = field(default_factory=list)
    why: str = ""
    steps: list[str] = field(default_factory=list)
    evidence: str = ""
    source_idx: int = 0


@dataclass
class Result:
    accepted: list[Task] = field(default_factory=list)
    rejected: list[tuple[object, str]] = field(default_factory=list)

    @property
    def counts(self) -> Counter:
        return Counter(reason for _, reason in self.rejected)


def validate_items(items: list, messages: list[Message], roster: list[Member]) -> Result:
    return Result()
