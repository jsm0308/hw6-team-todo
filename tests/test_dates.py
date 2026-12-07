from datetime import date

import pytest

from teamtodo.dates import resolve_due

MON = date(2026, 12, 7)  # 월요일


@pytest.mark.parametrize("text, expected", [
    ("오늘까지", date(2026, 12, 7)),
    ("내일까지", date(2026, 12, 8)),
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
