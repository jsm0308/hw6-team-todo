import json

from teamtodo.llm import Stats
from teamtodo.service import chat_id_of, process_chat
from teamtodo.store import Store
from teamtodo.validate import Member

CHAT = """\
--------------- 2026년 12월 7일 월요일 ---------------
[장승민] [오후 3:12] 데이터 검사는 내가 내일까지 할게
[이건] [오후 3:13] 그거 끝나면 나는 금요일까지 발표 자료 만들게
"""
ROSTER = [Member("장승민", ("승민",), "me@gmail.com"), Member("이건", ("건",), "me@khu.ac.kr")]
REPLY = json.dumps({"tasks": [
    {"id": "T1", "who": "승민", "title": "데이터 검사", "due_text": "내일까지", "evidence": "데이터 검사는 내가 내일까지 할게"},
    {"id": "T2", "who": "이건", "title": "발표 자료", "due_text": "금요일까지", "deps": ["T1", "T9"],
     "evidence": "나는 금요일까지 발표 자료 만들게"},
    {"id": "T3", "who": "이건", "title": "회식 예약", "evidence": "회식은 건이가 잡기로 함"},
    {"id": "T4", "who": "교수님", "title": "피드백", "evidence": "데이터 검사는 내가 내일까지 할게"},
]}, ensure_ascii=False)


def test_pipeline_keeps_valid_tasks_and_counts_every_discard():
    out = process_chat(CHAT, ROSTER, lambda p: REPLY, Stats())
    assert out.source == "llm"
    assert [(t.id, t.who) for t in out.tasks] == [("T1", "장승민"), ("T2", "이건")]
    assert out.tasks[1].deps == ["T1"]
    assert out.discarded == {"no_evidence": 1, "unknown_assignee": 1}
    assert [i.code for i in out.issues] == ["unknown_dep"]


def test_pipeline_still_works_without_llm():
    out = process_chat(CHAT, ROSTER, None, Stats())
    assert out.source == "fallback"
    assert {t.title for t in out.tasks} == {"데이터 검사", "그거 끝나면 발표 자료"}


def test_chat_id_ignores_trailing_whitespace_but_not_content():
    assert chat_id_of(CHAT) == chat_id_of(CHAT + "\n\n")
    assert chat_id_of(CHAT) != chat_id_of(CHAT.replace("내일", "모레"))


# 저장: 재시작(재배포) 뒤에도 남아야 한다
def test_store_keeps_roster_sent_log_and_counters_across_reopen(tmp_path):
    db = tmp_path / "app.db"
    s = Store(db)
    s.save_roster(ROSTER)
    s.mark_sent("c1", "me@gmail.com")
    s.add_stats(Stats(llm_calls=2, llm_failures=1, fallbacks=1), discarded=3)
    s.save_run("c1", "llm", [{"id": "T1"}])
    s.close()

    s = Store(db)
    assert s.load_roster() == ROSTER
    assert s.sent_pairs() == {("c1", "me@gmail.com")}
    assert s.totals() == {"runs": 1, "llm_calls": 2, "llm_failures": 1, "fallbacks": 1, "discarded": 3}
    assert s.ping()


def test_empty_store_has_empty_roster_and_zero_totals(tmp_path):
    s = Store(tmp_path / "new.db")
    assert s.load_roster() == []
    assert s.totals()["runs"] == 0
