"""할 일 사이의 선행 관계를 정리하고 일정 문제를 찾는다."""
import re
from dataclasses import dataclass

from teamtodo.validate import Task


@dataclass(frozen=True)
class Issue:
    code: str
    task: str
    other: str


def _reaches(graph: dict[str, list[str]], start: str, goal: str) -> bool:
    stack, seen = [start], set()
    while stack:
        node = stack.pop()
        if node == goal:
            return True
        if node not in seen:
            seen.add(node)
            stack.extend(graph.get(node, []))
    return False


def link_tasks(tasks: list[Task]) -> list[Issue]:
    """deps를 제자리에서 정리한다. 없는 업무·순환 연결은 지우고, 마감 역전은 경고만 한다."""
    by_id = {t.id: t for t in tasks}
    graph: dict[str, list[str]] = {}
    issues: list[Issue] = []
    for t in tasks:
        kept = []
        for dep in t.deps:
            if dep not in by_id:
                issues.append(Issue("unknown_dep", t.id, dep))
            elif _reaches(graph, dep, t.id):
                issues.append(Issue("cycle", t.id, dep))
            elif dep not in kept:
                kept.append(dep)
                graph.setdefault(t.id, []).append(dep)
        t.deps = kept
    for t in tasks:
        for dep in t.deps:
            pre = by_id[dep]
            if t.due and pre.due and t.due < pre.due:
                issues.append(Issue("schedule_conflict", t.id, dep))
    return issues


def _title_key(title: str) -> str:
    return re.sub(r"[\W_]+", "", title)


def merge_duplicates(tasks: list[Task]) -> list[Task]:
    kept: dict[tuple[str, str], Task] = {}
    alias: dict[str, str] = {}
    due_from: dict[str, int] = {}  # 지금 기한이 나온 메시지 번호
    for t in tasks:
        key = (t.who, _title_key(t.title))
        if key not in kept:
            kept[key] = t
            due_from[t.id] = t.source_idx if t.due else -1
            continue
        first = kept[key]
        alias[t.id] = first.id
        first.steps += [s for s in t.steps if s not in first.steps]
        first.deps += [d for d in t.deps if d not in first.deps]
        if t.due and t.source_idx > due_from[first.id]:
            first.due, due_from[first.id] = t.due, t.source_idx
    merged = list(kept.values())
    for t in merged:
        t.deps = [d for d in dict.fromkeys(alias.get(d, d) for d in t.deps) if d != t.id]
    return merged
