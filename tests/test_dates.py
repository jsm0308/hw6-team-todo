from datetime import date

import pytest

from teamtodo.dates import resolve_due

MON = date(2026, 12, 7)  # 월요일


@pytest.mark.parametrize("text, expected", [
    ("오늘까지", date(2026, 12, 7)),
    ("내일까지", date(2026, 12, 9)),  # 게이트 확인용으로 일부러 틀린 기대값
    ("모레", date(2026, 12, 9)),
    ("금요일까지", date(2026, 12, 11)),
    ("이번 주 수요일", date(2026, 12, 9)),
    ("다음 주 월요일까지", date(2026, 12, 14)),
    ("12/10", date(2026, 12, 10)),
    ("12월 10일까지", date(2026, 12, 10)),
    ("2026-12-15", date(2026, 12, 15)),
])
def test_due_is_counted_from_the_message_date(text, expected):
    assert resolve_due(text, MON) == expected


def test_weekday_said_on_that_same_day_means_that_day():
    assert resolve_due("월요일까지", MON) == MON


def test_same_words_on_a_different_day_give_a_different_date():
    assert resolve_due("내일까지", date(2026, 12, 31)) == date(2027, 1, 1)


@pytest.mark.parametrize("text", [None, "", "나중에", "곧", "13/40"])
def test_unreadable_expression_gives_no_due(text):
    assert resolve_due(text, MON) is None


# 실제 ChatKHU 실행에서 배운 것: 기한에 시간대를 붙여 낸다("금요일 오전까지")
@pytest.mark.parametrize("text, expected", [
    ("금요일 오전까지", date(2026, 12, 11)),
    ("내일 저녁까지", date(2026, 12, 8)),
    ("12월 10일 오후 6시까지", date(2026, 12, 10)),
    ("다음 주 월요일 아침", date(2026, 12, 14)),
])
def test_time_of_day_after_the_day_is_ignored(text, expected):
    assert resolve_due(text, MON) == expected
