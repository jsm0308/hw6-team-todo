"""서브에이전트 정확성 리뷰에서 재현된 검증 결함."""
from datetime import date, datetime

from teamtodo.chatlog import Message
from teamtodo.validate import Member, validate_items

MSGS = [Message(1, "장승민", datetime(2026, 12, 7, 15, 0), "데이터 검사는 내가 내일까지 할게")]
ROSTER = [Member("장승민", ("승민",)), Member("이건", ("건",))]
EV = "데이터 검사는 내가 내일까지 할게"


def item(**kw):
    return {"id": "T1", "who": "장승민", "title": "데이터 검사", "evidence": EV} | kw


# 리뷰 1: deps·steps가 리스트가 아니면 500 또는 글자 단위로 쪼개짐
def test_non_list_deps_and_steps_do_not_crash():
    r = validate_items([item(deps=1, steps=3)], MSGS, ROSTER)
    assert r.accepted[0].deps == [] and r.accepted[0].steps == []


def test_single_string_deps_and_steps_are_kept_whole():
    r = validate_items([item(deps="T9", steps="자료 수집")], MSGS, ROSTER)
    assert r.accepted[0].deps == ["T9"] and r.accepted[0].steps == ["자료 수집"]


# 리뷰 4: id 없는 항목이 먼저 오면 뒤 항목 id가 밀려 deps가 다른 업무를 가리킴
def test_explicit_ids_are_kept_even_after_an_item_without_id():
    items = [item(id=None, title="A"), item(id="T1", title="B"), item(id="T2", title="C"),
             item(id="T3", title="D", deps=["T1"])]
    by_title = {t.title: t for t in validate_items(items, MSGS, ROSTER).accepted}
    assert (by_title["B"].id, by_title["C"].id, by_title["D"].id) == ("T1", "T2", "T3")
    assert by_title["A"].id not in {"T1", "T2", "T3"}
    assert by_title["D"].deps == ["T1"]


# 리뷰 참고: 다른 사람의 별명이 실제 이름을 가림
def test_exact_name_wins_over_someone_elses_alias():
    roster = [Member("장승민", ("이건",)), Member("이건")]
    assert validate_items([item(who="이건")], MSGS, roster).accepted[0].who == "이건"


# 리뷰 5: 너무 짧은 근거가 통과하고, 같은 문장이 여러 번 나오면 첫 메시지가 기준이 됨
def test_too_short_evidence_is_no_evidence():
    assert validate_items([item(evidence="할게")], MSGS, ROSTER).counts["no_evidence"] == 1


def test_repeated_sentence_uses_the_assignees_own_message():
    msgs = [Message(1, "장승민", datetime(2026, 12, 1, 9, 0), "자료 조사 할게"),
            Message(2, "이건", datetime(2026, 12, 7, 9, 0), "자료 조사 할게")]
    t = validate_items([item(who="이건", evidence="자료 조사 할게", due_text="내일까지")], msgs, ROSTER).accepted[0]
    assert (t.source_idx, t.start, t.due) == (2, date(2026, 12, 7), date(2026, 12, 8))


def test_repeated_sentence_without_assignee_match_uses_the_latest_message():
    msgs = [Message(1, "이건", datetime(2026, 12, 1, 9, 0), "@승민 자료 조사 부탁해"),
            Message(2, "이건", datetime(2026, 12, 7, 9, 0), "@승민 자료 조사 부탁해")]
    t = validate_items([item(evidence="자료 조사 부탁해")], msgs, ROSTER).accepted[0]
    assert t.source_idx == 2
