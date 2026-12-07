from datetime import datetime

from teamtodo.chatlog import parse_chat

SAMPLE = """\
팀플방 님과 카카오톡 대화
저장한 날짜 : 2026-12-07 15:00:00

--------------- 2026년 12월 7일 월요일 ---------------
[장승민] [오후 3:12] 데이터 검사는 내가 내일까지 할게
[이건] [오후 12:05] 나는 금요일까지 발표 자료 만들게
[이신형] [오전 12:30] 보고서 초안은
내가 맡을게
--------------- 2026년 12월 8일 화요일 ---------------
[장승민] [오전 9:01] 확인!
"""


def test_parses_speaker_time_and_text():
    msgs = parse_chat(SAMPLE)
    assert msgs[0].speaker == "장승민"
    assert msgs[0].at == datetime(2026, 12, 7, 15, 12)
    assert msgs[0].text == "데이터 검사는 내가 내일까지 할게"


def test_noon_and_midnight_convert_to_24_hour_clock():
    msgs = parse_chat(SAMPLE)
    assert msgs[1].at == datetime(2026, 12, 7, 12, 5)
    assert msgs[2].at == datetime(2026, 12, 7, 0, 30)


def test_line_without_prefix_continues_previous_message():
    msgs = parse_chat(SAMPLE)
    assert msgs[2].text == "보고서 초안은\n내가 맡을게"


def test_date_header_changes_date_and_messages_are_numbered_from_1():
    msgs = parse_chat(SAMPLE)
    assert [m.idx for m in msgs] == [1, 2, 3, 4]
    assert msgs[3].at == datetime(2026, 12, 8, 9, 1)


def test_header_and_blank_lines_are_not_messages():
    assert parse_chat("팀플방 님과 카카오톡 대화\n저장한 날짜 : 2026-12-07 15:00:00\n\n") == []
