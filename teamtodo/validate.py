"""LLM(또는 규칙 기반 추출)이 낸 할 일 항목을 검증한다."""
from collections import Counter
from dataclasses import dataclass, field
from datetime import date

from teamtodo.chatlog import Message
from teamtodo.dates import resolve_due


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


def _squash(text: str) -> str:
    return " ".join(text.split())


def _find_source(evidence, messages: list[Message]) -> Message | None:
    """근거 전체가 한 메시지에 있거나, 이어 붙인 경우 줄마다 어떤 메시지에 그대로 있어야 한다. 기준은 첫 줄의 메시지다."""
    if not isinstance(evidence, str) or not evidence.strip():
        return None

    def holder(quote: str) -> Message | None:
        return next((m for m in messages if quote in _squash(m.text)), None)

    if whole := holder(_squash(evidence)):
        return whole
    holders = [holder(_squash(line)) for line in evidence.splitlines() if line.strip()]
    return holders[0] if holders and all(holders) else None


def _canonical(who, roster: list[Member]) -> str | None:
    if not isinstance(who, str):
        return None
    who = who.strip().lstrip("@")
    return next((m.name for m in roster if who == m.name or who in m.aliases), None)


def validate_items(items: list, messages: list[Message], roster: list[Member]) -> Result:
    result, used_ids = Result(), set()
    for raw in items:
        if not isinstance(raw, dict) or not isinstance(raw.get("title"), str) or not raw["title"].strip():
            result.rejected.append((raw, "bad_format"))
            continue
        source = _find_source(raw.get("evidence"), messages)
        if source is None:
            result.rejected.append((raw, "no_evidence"))
            continue
        who = _canonical(raw.get("who"), roster)
        if who is None:
            result.rejected.append((raw, "unknown_assignee"))
            continue
        start = source.at.date()
        due = resolve_due(raw.get("due_text"), start) or resolve_due(raw.get("due"), start)
        if due is not None and due < start:
            result.rejected.append((raw, "bad_due"))
            continue
        tid = raw.get("id") if isinstance(raw.get("id"), str) and raw["id"] not in used_ids else None
        while tid is None or tid in used_ids:
            tid = f"T{len(used_ids) + 1}" if tid is None else tid + "'"
        used_ids.add(tid)
        result.accepted.append(Task(
            id=tid, who=who, title=raw["title"].strip(), start=start, due=due,
            deps=[d for d in raw.get("deps") or [] if isinstance(d, str)],
            why=raw.get("why") if isinstance(raw.get("why"), str) else "",
            steps=[s for s in raw.get("steps") or [] if isinstance(s, str)],
            evidence=_squash(raw["evidence"]), source_idx=source.idx,
        ))
    return result
