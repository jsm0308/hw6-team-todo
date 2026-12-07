"""서브에이전트 정확성 리뷰에서 재현된 중복 합치기·규칙 기반 추출 결함."""
from datetime import date, datetime

import pytest

from teamtodo.chatlog import Message
from teamtodo.llm import rule_extract
from teamtodo.roadmap import link_tasks, merge_duplicates
from teamtodo.validate import Task

D7 = date(2026, 12, 7)


def task(tid, src, due=None, deps=()):
    return Task(id=tid, who="장승민", title="데이터 검사", start=D7, due=due, deps=list(deps), source_idx=src)


# 리뷰 6: 합칠 때 가장 나중 메시지의 기한을 따라야 하고, 기한이 사라지면 안 된다
def test_latest_message_due_wins_regardless_of_list_order():
    merged = merge_duplicates([task("A", 1, date(2026, 12, 8)), task("B", 9, date(2026, 12, 20)),
                               task("C", 5, date(2026, 12, 10))])
    assert merged[0].due == date(2026, 12, 20)


def test_due_is_not_lost_when_the_kept_item_has_none():
    merged = merge_duplicates([task("A", 9), task("B", 2, date(2026, 12, 10))])
    assert merged[0].due == date(2026, 12, 10)


def test_duplicate_pointing_at_its_twin_does_not_become_a_fake_cycle():
    merged = merge_duplicates([task("A", 1), task("B", 2, deps=["A"])])
    assert merged[0].deps == [] and link_tasks(merged) == []


# 리뷰 8: 끝말에 붙은 ㅋㅋ·ㅎㅎ, 멘션 뒤 '님'·구두점
def _one(text):
    return rule_extract([Message(1, "장승민", datetime(2026, 12, 7, 16, 0), text)])


@pytest.mark.parametrize("text", ["데이터 검사는 내가 내일까지 할게ㅋㅋ", "데이터 검사는 내가 내일까지 할게요ㅎㅎ"])
def test_laughter_glued_to_the_promise_is_ignored(text):
    assert _one(text)[0]["title"] == "데이터 검사"


@pytest.mark.parametrize("text", ["@이신형님 보고서 써줘", "@이신형, 보고서 써줘"])
def test_mention_honorific_and_punctuation_are_stripped(text):
    t = _one(text)[0]
    assert (t["who"], t["title"]) == ("이신형", "보고서")
