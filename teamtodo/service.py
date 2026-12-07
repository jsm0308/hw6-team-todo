"""대화 한 개를 처리하는 흐름: 파싱 → 추출(LLM 또는 규칙) → 검증 → 합치기 → 선행 관계 정리."""
from collections import Counter
from dataclasses import dataclass, field

from teamtodo.llm import Call, Stats
from teamtodo.roadmap import Issue
from teamtodo.validate import Member, Task


@dataclass
class Outcome:
    chat_id: str
    source: str
    tasks: list[Task] = field(default_factory=list)
    discarded: Counter = field(default_factory=Counter)
    issues: list[Issue] = field(default_factory=list)


def chat_id_of(text: str) -> str:
    return ""


def process_chat(text: str, roster: list[Member], call: Call | None, stats: Stats) -> Outcome:
    return Outcome("", "")
