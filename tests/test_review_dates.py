"""서브에이전트 정확성 리뷰에서 재현된 날짜·대화 파싱 결함."""
from datetime import date

from teamtodo.chatlog import parse_chat
from teamtodo.dates import resolve_due

WED = date(2026, 12, 9)


# 리뷰 2: 연말에 말한 "1/5까지"가 올해 1월로 계산되어 버려짐
def test_month_day_far_in_the_past_rolls_over_to_next_year():
    assert resolve_due("1/5까지", date(2026, 12, 30)) == date(2027, 1, 5)
    assert resolve_due("1월 5일까지", date(2026, 12, 30)) == date(2027, 1, 5)


def test_recent_past_month_day_stays_in_this_year():
    assert resolve_due("12/1까지", date(2026, 12, 7)) == date(2026, 12, 1)  # 이후 bad_due로 걸러진다


# 리뷰 7: 이미 지난 "이번 주 월요일"이 다음 주로 계산됨
def test_this_week_weekday_is_within_this_week_even_if_past():
    assert resolve_due("이번 주 월요일까지", WED) == date(2026, 12, 7)
    assert resolve_due("이번 주 금요일까지", WED) == date(2026, 12, 11)


def test_bare_weekday_still_means_the_next_one():
    assert resolve_due("월요일까지", WED) == date(2026, 12, 14)


# 리뷰 3: 존재하지 않는 날짜·시각이 있으면 500
def test_impossible_date_header_is_ignored():
    text = ("--------------- 2026년 12월 7일 월요일 ---------------\n"
            "--------------- 2026년 2월 30일 월요일 ---------------\n"
            "[장승민] [오후 3:00] 할게\n")
    msgs = parse_chat(text)
    assert [(m.speaker, m.at.date()) for m in msgs] == [("장승민", date(2026, 12, 7))]


def test_impossible_time_line_becomes_part_of_the_previous_message():
    text = ("--------------- 2026년 12월 7일 월요일 ---------------\n"
            "[장승민] [오후 3:00] 할게\n"
            "[이건] [오후 3:75] 이상한 줄\n")
    msgs = parse_chat(text)
    assert len(msgs) == 1 and msgs[0].text.endswith("[이건] [오후 3:75] 이상한 줄")
