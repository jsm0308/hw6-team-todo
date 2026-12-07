from datetime import date, datetime

from teamtodo.chatlog import Message
from teamtodo.validate import Member, validate_items

MSGS = [
    Message(1, "장승민", datetime(2026, 12, 7, 15, 12), "데이터 검사는 내가 내일까지 할게"),
    Message(2, "이건", datetime(2026, 12, 8, 9, 0), "나는 금요일까지\n발표 자료 만들게"),
]
ROSTER = [
    Member("장승민", aliases=("승민",), email="me@gmail.com"),
    Member("이건", aliases=("건",), email="me@khu.ac.kr"),
]


def item(**kw):
    base = {"id": "T1", "who": "장승민", "title": "데이터 검사", "evidence": "데이터 검사는 내가 내일까지 할게"}
    return base | kw


# 규칙 1: 근거 문장이 원문 대화에 그대로 있어야 한다
def test_item_quoting_a_real_message_is_accepted_and_linked_to_it():
    r = validate_items([item()], MSGS, ROSTER)
    assert [t.title for t in r.accepted] == ["데이터 검사"]
    assert r.accepted[0].source_idx == 1
    assert r.accepted[0].start == date(2026, 12, 7)


def test_paraphrased_evidence_is_discarded_as_no_evidence():
    r = validate_items([item(evidence="승민이 데이터 검사를 맡기로 함")], MSGS, ROSTER)
    assert r.accepted == []
    assert r.counts["no_evidence"] == 1


def test_missing_or_blank_evidence_is_discarded_as_no_evidence():
    r = validate_items([item(evidence=None), item(id="T2", evidence="  ")], MSGS, ROSTER)
    assert r.accepted == []
    assert r.counts["no_evidence"] == 2


def test_evidence_matches_even_if_line_breaks_were_flattened():
    r = validate_items([item(who="이건", title="발표 자료", evidence="나는 금요일까지 발표 자료 만들게")], MSGS, ROSTER)
    assert r.accepted[0].source_idx == 2


# 실제 ChatKHU 실행에서 배운 것: 근거를 여러 메시지에서 줄바꿈으로 이어 붙여 낸다
def test_evidence_joined_from_several_messages_is_accepted_when_every_line_is_quoted():
    joined = "데이터 검사는 내가 내일까지 할게\n나는 금요일까지\n발표 자료 만들게"
    r = validate_items([item(evidence=joined)], MSGS, ROSTER)
    assert r.accepted and r.accepted[0].source_idx == 1  # 첫 줄의 메시지가 기준


def test_joined_evidence_with_one_invented_line_is_still_no_evidence():
    joined = "데이터 검사는 내가 내일까지 할게\n승민이 검사 결과도 공유하기로 함"
    r = validate_items([item(evidence=joined)], MSGS, ROSTER)
    assert r.counts["no_evidence"] == 1


# 규칙 2: 담당자는 팀원 명단(별명 포함)에 있어야 한다
def test_alias_is_mapped_to_the_roster_name():
    r = validate_items([item(who="승민")], MSGS, ROSTER)
    assert r.accepted[0].who == "장승민"


def test_assignee_not_in_roster_is_discarded():
    r = validate_items([item(who="김철수")], MSGS, ROSTER)
    assert r.accepted == []
    assert r.counts["unknown_assignee"] == 1


# 규칙 3: 상대 기한은 근거 메시지 날짜 기준, 메시지보다 앞선 마감은 버린다
def test_relative_due_is_resolved_from_the_evidence_message_date():
    r = validate_items([item(due_text="내일까지", due="2026-01-01")], MSGS, ROSTER)
    assert r.accepted[0].due == date(2026, 12, 8)


def test_iso_due_is_used_when_there_is_no_due_text():
    r = validate_items([item(due="2026-12-10")], MSGS, ROSTER)
    assert r.accepted[0].due == date(2026, 12, 10)


def test_due_before_the_message_date_is_discarded_as_bad_due():
    r = validate_items([item(due="2026-12-01")], MSGS, ROSTER)
    assert r.accepted == []
    assert r.counts["bad_due"] == 1


def test_item_without_any_due_is_kept_with_no_due():
    r = validate_items([item()], MSGS, ROSTER)
    assert r.accepted[0].due is None


# 형식 검증
def test_non_object_or_titleless_item_is_discarded_as_bad_format():
    r = validate_items(["그냥 문장", item(title="")], MSGS, ROSTER)
    assert r.accepted == []
    assert r.counts["bad_format"] == 2


def test_missing_id_gets_a_generated_unique_id():
    r = validate_items([item(id=None), item(id=None, title="데이터 정리")], MSGS, ROSTER)
    ids = [t.id for t in r.accepted]
    assert len(set(ids)) == 2 and all(ids)
