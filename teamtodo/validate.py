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


MIN_EVIDENCE_CHARS = 4


def _as_list(value) -> list[str]:
    if isinstance(value, str):
        return [value] if value.strip() else []
    if isinstance(value, list):
        return [v for v in value if isinstance(v, str)]
    return []


def _candidates(evidence, messages: list[Message]) -> list[Message]:
    """근거가 그대로 들어 있는 메시지 후보. 이어 붙인 근거는 줄마다 원문에 있어야 하고, 후보는 첫 줄 기준이다."""
    if not isinstance(evidence, str) or len("".join(evidence.split())) < MIN_EVIDENCE_CHARS:
        return []

    def holders(quote: str) -> list[Message]:
        return [m for m in messages if quote in _squash(m.text)]

    if whole := holders(_squash(evidence)):
        return whole
    per_line = [holders(_squash(line)) for line in evidence.splitlines() if line.strip()]
    return per_line[0] if per_line and all(per_line) else []


def _canonical(who, roster: list[Member]) -> str | None:
    if not isinstance(who, str):
        return None
    who = who.strip().lstrip("@")
    exact = next((m.name for m in roster if who == m.name), None)
    return exact or next((m.name for m in roster if who in m.aliases), None)


def _pick_source(candidates: list[Message], who: str, roster: list[Member]) -> Message:
    """같은 문장이 여러 번 나오면 담당자가 직접 한 말, 없으면 가장 최근 메시지를 기준으로 삼는다."""
    own = [m for m in candidates if _canonical(m.speaker, roster) == who]
    return (own or candidates)[-1]


def validate_items(items: list, messages: list[Message], roster: list[Member]) -> Result:
    result, used_ids, next_no = Result(), set(), 1
    reserved = {raw["id"] for raw in items if isinstance(raw, dict) and isinstance(raw.get("id"), str)}
    for raw in items:
        if not isinstance(raw, dict) or not isinstance(raw.get("title"), str) or not raw["title"].strip():
            result.rejected.append((raw, "bad_format"))
            continue
        candidates = _candidates(raw.get("evidence"), messages)
        if not candidates:
            result.rejected.append((raw, "no_evidence"))
            continue
        who = _canonical(raw.get("who"), roster)
        if who is None:
            result.rejected.append((raw, "unknown_assignee"))
            continue
        source = _pick_source(candidates, who, roster)
        start = source.at.date()
        due = resolve_due(raw.get("due_text"), start) or resolve_due(raw.get("due"), start)
        if due is not None and due < start:
            result.rejected.append((raw, "bad_due"))
            continue
        tid = raw.get("id") if isinstance(raw.get("id"), str) and raw["id"] not in used_ids else None
        while tid is None or tid in used_ids:
            tid, next_no = f"T{next_no}", next_no + 1
            if tid in reserved:
                tid = None
        used_ids.add(tid)
        result.accepted.append(Task(
            id=tid, who=who, title=raw["title"].strip(), start=start, due=due,
            deps=_as_list(raw.get("deps")),
            why=raw.get("why") if isinstance(raw.get("why"), str) else "",
            steps=_as_list(raw.get("steps")),
            evidence=_squash(raw["evidence"]), source_idx=source.idx,
        ))
    return result
