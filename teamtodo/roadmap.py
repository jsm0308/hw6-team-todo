"""할 일 사이의 선행 관계를 정리하고 일정 문제를 찾는다."""
from dataclasses import dataclass

from teamtodo.validate import Task


@dataclass(frozen=True)
class Issue:
    code: str
    task: str
    other: str


def link_tasks(tasks: list[Task]) -> list[Issue]:
    return []


def merge_duplicates(tasks: list[Task]) -> list[Task]:
    return tasks
