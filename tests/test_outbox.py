from datetime import date

from teamtodo.outbox import Planned, build_digest, deliver, plan_emails, recipients_for, sending_enabled
from teamtodo.validate import Member, Task

ME = Member("장승민", email="me@gmail.com")
KHU = Member("이건", email="Me@KHU.ac.kr")
NOMAIL = Member("이신형")
ROSTER = [ME, KHU, NOMAIL]
D7 = date(2026, 12, 7)

TASKS = [
    Task("A", "장승민", "데이터 검사", D7, due=date(2026, 12, 9)),
    Task("B", "이건", "발표 자료", D7, due=date(2026, 12, 11), deps=["A"]),
    Task("C", "장승민", "회의록 정리", D7, due=date(2026, 12, 8)),
    Task("D", "이신형", "보고서 초안", D7),
]


# 규칙 7: 수신자는 명단에 등록된 주소만
def test_only_roster_addresses_are_sent_and_case_is_ignored():
    plans = plan_emails("c1", ["me@gmail.com", "me@khu.ac.kr", "stranger@gmail.com"], ROSTER, set(), True)
    assert plans == [Planned("me@gmail.com", "send"), Planned("me@khu.ac.kr", "send"),
                     Planned("stranger@gmail.com", "skip", "not_in_roster")]


def test_members_with_tasks_but_no_email_are_reported_not_mailed():
    members, no_email = recipients_for(TASKS, ROSTER)
    assert [m.name for m in members] == ["장승민", "이건"]
    assert no_email == ["이신형"]


# 규칙 8: 같은 대화를 같은 사람에게 두 번 보내지 않는다
def test_already_sent_chat_and_address_pair_is_skipped():
    plans = plan_emails("c1", ["me@gmail.com"], ROSTER, {("c1", "me@gmail.com")}, True)
    assert plans == [Planned("me@gmail.com", "skip", "already_sent")]


def test_same_address_for_a_new_chat_is_sent():
    assert plan_emails("c2", ["me@gmail.com"], ROSTER, {("c1", "me@gmail.com")}, True)[0].action == "send"


def test_duplicate_address_in_one_request_is_planned_once():
    assert len(plan_emails("c1", ["me@gmail.com", "ME@gmail.com"], ROSTER, set(), True)) == 1


# 규칙 9: 발송 설정이 없으면 미리보기만
def test_disabled_sending_gives_preview():
    assert plan_emails("c1", ["me@gmail.com"], ROSTER, set(), False) == [Planned("me@gmail.com", "preview", "send_disabled")]


def test_sending_needs_the_flag_and_smtp_credentials():
    full = {"EMAIL_SEND_ENABLED": "1", "SMTP_USER": "me@gmail.com", "SMTP_PASSWORD": "x"}
    assert sending_enabled(full)
    assert not sending_enabled(full | {"EMAIL_SEND_ENABLED": "0"})
    assert not sending_enabled(full | {"SMTP_PASSWORD": ""})
    assert not sending_enabled({})


# 사람별 메일 본문
def test_digest_lists_only_my_tasks_earliest_due_first():
    subject, body = build_digest(ME, TASKS)
    assert "장승민" in subject and "2건" in subject
    assert body.index("회의록 정리") < body.index("데이터 검사")
    assert "보고서 초안" not in body


def test_digest_shows_who_is_waiting_for_my_task_and_what_I_wait_for():
    _, mine = build_digest(ME, TASKS)
    assert "발표 자료(이건)" in mine  # 내 데이터 검사를 기다리는 업무
    _, theirs = build_digest(KHU, TASKS)
    assert "데이터 검사(장승민)" in theirs  # 이건이 기다리는 선행 업무


# 실제 전송 결과 기록
def test_only_successful_sends_are_recorded_and_one_failure_does_not_stop_others():
    sent, calls = set(), []

    def send(to, subject, body):
        calls.append(to)
        if to == "me@gmail.com":
            raise OSError("smtp down")

    plans = [Planned("me@gmail.com", "send"), Planned("me@khu.ac.kr", "send"), Planned("x@y.z", "skip", "not_in_roster")]
    digests = {"me@gmail.com": ("s", "b"), "me@khu.ac.kr": ("s", "b")}
    out = deliver(plans, digests, send, "c1", sent)
    assert calls == ["me@gmail.com", "me@khu.ac.kr"]
    assert sent == {("c1", "me@khu.ac.kr")}
    assert out[0] == Planned("me@gmail.com", "skip", "send_failed")
    assert out[1] == Planned("me@khu.ac.kr", "sent")
    assert out[2] == plans[2]
