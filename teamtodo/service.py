"""대화 한 개를 처리하는 흐름: 파싱 → 추출(LLM 또는 규칙) → 검증 → 합치기 → 선행 관계 정리."""
import hashlib
from collections import Counter
from dataclasses import dataclass, field

from teamtodo.chatlog import parse_chat
from teamtodo.llm import Call, Stats, extract_tasks
from teamtodo.roadmap import Issue, link_tasks, merge_duplicates
from teamtodo.validate import Member, Task, validate_items


@dataclass
class Outcome:
    chat_id: str
    source: str
    tasks: list[Task] = field(default_factory=list)
    discarded: Counter = field(default_factory=Counter)
    issues: list[Issue] = field(default_factory=list)


def chat_id_of(text: str) -> str:
    return hashlib.sha256(text.strip().encode()).hexdigest()[:16]


def process_chat(text: str, roster: list[Member], call: Call | None, stats: Stats) -> Outcome:
    messages = parse_chat(text)
    items, source = extract_tasks(messages, roster, call, stats)
    result = validate_items(items, messages, roster)
    tasks = merge_duplicates(result.accepted)
    issues = link_tasks(tasks)
    return Outcome(chat_id_of(text), source, tasks, result.counts, issues)
