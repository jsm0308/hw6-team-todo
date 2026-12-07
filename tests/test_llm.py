import json
from datetime import datetime

import pytest

from teamtodo.chatlog import Message
from teamtodo.llm import Stats, build_prompt, client_from_env, extract_tasks, make_chatkhu_call, rule_extract
from teamtodo.validate import Member

MSGS = [
    Message(1, "장승민", datetime(2026, 12, 7, 15, 12), "데이터 검사는 내가 내일까지 할게"),
    Message(2, "이건", datetime(2026, 12, 7, 15, 13), "@이신형 보고서 초안 금요일까지 부탁해"),
    Message(3, "이신형", datetime(2026, 12, 7, 15, 14), "ㅇㅋ"),
]
ROSTER = [Member("장승민", email="me@gmail.com"), Member("이건", email="me@khu.ac.kr"), Member("이신형")]
GOOD = json.dumps({"tasks": [{"id": "T1", "who": "장승민", "title": "데이터 검사",
                              "evidence": "데이터 검사는 내가 내일까지 할게", "due_text": "내일까지"}]}, ensure_ascii=False)


def scripted(*replies):
    """차례대로 응답(또는 예외)을 돌려주는 가짜 LLM. 몇 번 불렸는지 기록한다."""
    seen = []

    def call(prompt):
        seen.append(prompt)
        r = replies[len(seen) - 1]
        if isinstance(r, Exception):
            raise r
        return r
    call.seen = seen
    return call


def test_valid_json_reply_is_used_with_one_call():
    stats, call = Stats(), scripted(GOOD)
    items, source = extract_tasks(MSGS, ROSTER, call, stats)
    assert source == "llm" and items[0]["title"] == "데이터 검사"
    assert (stats.llm_calls, stats.llm_failures, stats.fallbacks) == (1, 0, 0)


def test_json_inside_a_code_fence_is_accepted():
    items, source = extract_tasks(MSGS, ROSTER, scripted(f"```json\n{GOOD}\n```"), Stats())
    assert source == "llm" and len(items) == 1


def test_non_json_reply_is_retried_exactly_once():
    stats, call = Stats(), scripted("할 일은 데이터 검사입니다.", GOOD)
    items, source = extract_tasks(MSGS, ROSTER, call, stats)
    assert source == "llm" and len(call.seen) == 2
    assert (stats.llm_calls, stats.llm_failures) == (2, 1)


def test_two_bad_replies_fall_back_to_rules_without_a_third_call():
    stats, call = Stats(), scripted("모르겠어요", '{"tasks": "없음"}', GOOD)
    items, source = extract_tasks(MSGS, ROSTER, call, stats)
    assert source == "fallback" and len(call.seen) == 2
    assert stats.fallbacks == 1 and items == rule_extract(MSGS)


def test_timeouts_fall_back_to_rules():
    stats = Stats()
    items, source = extract_tasks(MSGS, ROSTER, scripted(TimeoutError(), TimeoutError()), stats)
    assert source == "fallback" and stats.llm_failures == 2 and items


def test_no_client_means_fallback_without_any_call():
    stats = Stats()
    items, source = extract_tasks(MSGS, ROSTER, None, stats)
    assert source == "fallback" and stats.llm_calls == 0 and stats.fallbacks == 1


def test_prompt_numbers_messages_and_names_members_but_never_sends_emails():
    text = json.dumps(build_prompt(MSGS, ROSTER), ensure_ascii=False)
    assert "[1] 장승민" in text and "이신형" in text
    assert "@gmail.com" not in text and "@khu.ac.kr" not in text


# 규칙 기반 대체 추출
def test_rule_extract_takes_self_assigned_task_from_speaker():
    t = rule_extract(MSGS)[0]
    assert (t["who"], t["title"], t["due_text"]) == ("장승민", "데이터 검사", "내일까지")
    assert t["evidence"] == MSGS[0].text


def test_rule_extract_takes_mentioned_member_as_assignee():
    t = rule_extract(MSGS)[1]
    assert (t["who"], t["title"], t["due_text"]) == ("이신형", "보고서 초안", "금요일까지")


def test_rule_extract_ignores_messages_without_a_task():
    assert len(rule_extract(MSGS)) == 2


def _one(speaker, text):
    return rule_extract([Message(1, speaker, datetime(2026, 12, 7, 16, 0), text)])


@pytest.mark.parametrize("text, who, title, due", [
    ("데이터 전처리는 내가 내일까지 끝낼게", "장승민", "데이터 전처리", "내일까지"),  # '할게' 말고 다른 ~ㄹ게
    ("아 그리고 GPU 예약은 내가 오늘 할게", "장승민", "GPU 예약", "오늘"),          # 군말, '까지' 없는 기한
    ("@이신형 발표 자료 그래프도 넣어줘", "이신형", "발표 자료 그래프도", None),      # '해줘' 말고 다른 ~줘
])
def test_rule_extract_handles_common_chat_phrasing(text, who, title, due):
    t = _one("장승민", text)[0]
    assert (t["who"], t["title"], t["due_text"]) == (who, title, due)


def test_rule_extract_finds_due_in_the_next_sentence_of_the_same_message():
    t = _one("장승민", "보고서는 마지막에 내가 합칠게. 다음 주 월요일까지")[0]
    assert t["title"].startswith("보고서") and t["due_text"] == "다음 주 월요일까지"


@pytest.mark.parametrize("text", ["ㅇㅋㅇㅋ", "근데 보고서는 누가 써?", "다들 수고! 이번 주 할 거 정리하자"])
def test_rule_extract_skips_chatter_and_questions(text):
    assert _one("이건", text) == []


# 실제 호출 함수: 키 없으면 만들지 않고, 키는 Authorization 헤더에만 넣는다
def test_no_key_in_env_gives_no_client():
    assert client_from_env({}) is None
    assert client_from_env({"FACTCHAT_API_KEY": "  "}) is None


def test_key_goes_only_into_the_authorization_header():
    sent = {}

    def fake_post(url, headers, body, timeout):
        sent.update(url=url, headers=headers, body=body, timeout=timeout)
        return {"choices": [{"message": {"content": GOOD}}]}

    call = make_chatkhu_call("sk-test-123", "https://gw.example/v1", "m1", 20, fake_post)
    assert call([{"role": "user", "content": "hi"}]) == GOOD
    assert sent["url"] == "https://gw.example/v1/chat/completions"
    assert sent["headers"]["Authorization"] == "Bearer sk-test-123"
    assert "sk-test-123" not in json.dumps(sent["body"]) and sent["timeout"] == 20
