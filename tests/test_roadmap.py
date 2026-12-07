from datetime import date

from teamtodo.roadmap import Issue, link_tasks, merge_duplicates
from teamtodo.validate import Task

D7 = date(2026, 12, 7)


def task(tid, deps=(), who="장승민", title=None, due=None, source_idx=1, steps=()):
    return Task(id=tid, who=who, title=title or f"업무 {tid}", start=D7, due=due,
                deps=list(deps), steps=list(steps), source_idx=source_idx)


# 규칙 4: 없는 업무를 가리키는 연결은 지우고, 순환을 만드는 연결은 거부한다
def test_dependency_on_unknown_task_is_removed():
    ts = [task("A"), task("B", deps=["A", "Z"])]
    issues = link_tasks(ts)
    assert ts[1].deps == ["A"]
    assert Issue("unknown_dep", "B", "Z") in issues


def test_dependency_that_closes_a_cycle_is_rejected():
    ts = [task("A", deps=["C"]), task("B", deps=["A"]), task("C", deps=["B"])]
    issues = link_tasks(ts)
    assert [i for i in issues if i.code == "cycle"] == [Issue("cycle", "C", "B")]
    assert ts[2].deps == []
    assert ts[0].deps == ["C"] and ts[1].deps == ["A"]


def test_self_dependency_is_a_cycle():
    ts = [task("A", deps=["A"])]
    assert link_tasks(ts) == [Issue("cycle", "A", "A")]
    assert ts[0].deps == []


# 규칙 5: 후행 업무 마감이 선행 업무 마감보다 빠르면 경고한다
def test_successor_due_before_predecessor_due_is_a_schedule_conflict():
    ts = [task("A", due=date(2026, 12, 10)), task("B", deps=["A"], due=date(2026, 12, 9))]
    assert link_tasks(ts) == [Issue("schedule_conflict", "B", "A")]
    assert ts[1].deps == ["A"]  # 경고만 하고 연결은 남긴다


def test_same_or_later_due_or_missing_due_is_fine():
    ts = [task("A", due=date(2026, 12, 10)), task("B", deps=["A"], due=date(2026, 12, 10)),
          task("C", deps=["A"])]
    assert link_tasks(ts) == []


# 규칙 6: 같은 담당자의 사실상 같은 제목은 하나로 합친다
def test_same_assignee_and_title_except_spacing_and_punctuation_are_merged():
    ts = [task("A", title="발표 자료 만들기", steps=["표지"], source_idx=1),
          task("B", title="발표자료 만들기.", steps=["결론"], source_idx=2)]
    merged = merge_duplicates(ts)
    assert [t.id for t in merged] == ["A"]
    assert merged[0].steps == ["표지", "결론"]


def test_later_message_due_wins_when_merging():
    ts = [task("A", title="데이터 검사", due=date(2026, 12, 8), source_idx=1),
          task("B", title="데이터 검사", due=date(2026, 12, 9), source_idx=5)]
    assert merge_duplicates(ts)[0].due == date(2026, 12, 9)


def test_different_assignees_are_not_merged():
    ts = [task("A", title="데이터 검사"), task("B", title="데이터 검사", who="이건")]
    assert len(merge_duplicates(ts)) == 2


def test_dependencies_on_a_merged_task_point_to_the_kept_one():
    ts = [task("A", title="데이터 검사"), task("B", title="데이터 검사 "), task("C", deps=["B"], who="이건")]
    merged = merge_duplicates(ts)
    assert next(t for t in merged if t.id == "C").deps == ["A"]
