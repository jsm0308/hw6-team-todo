"""카카오톡 PC 대화 내보내기(.txt)를 메시지 목록으로 바꾼다."""
import re
from dataclasses import dataclass, replace
from datetime import date, datetime

DATE_LINE = re.compile(r"^-+\s*(\d{4})년 (\d{1,2})월 (\d{1,2})일 \S+요일\s*-+$")
MSG_LINE = re.compile(r"^\[(.+?)\] \[(오전|오후) (\d{1,2}):(\d{2})\] ?(.*)$")


@dataclass(frozen=True)
class Message:
    idx: int
    speaker: str
    at: datetime
    text: str


def _hour24(ampm: str, hour: int) -> int:
    hour %= 12
    return hour + 12 if ampm == "오후" else hour


def parse_chat(text: str) -> list[Message]:
    msgs: list[Message] = []
    day: date | None = None
    for line in text.splitlines():
        if m := DATE_LINE.match(line.strip()):
            try:
                day = date(int(m[1]), int(m[2]), int(m[3]))
            except ValueError:  # 없는 날짜 줄은 무시하고 앞 날짜를 유지
                pass
            continue
        if day and (m := MSG_LINE.match(line)):
            try:
                at = datetime(day.year, day.month, day.day, _hour24(m[2], int(m[3])), int(m[4]))
            except ValueError:  # 없는 시각이면 메시지로 보지 않고 아래에서 앞 메시지에 이어 붙인다
                at = None
            if at:
                msgs.append(Message(len(msgs) + 1, m[1], at, m[5]))
                continue
        if msgs and line.strip():
            msgs[-1] = replace(msgs[-1], text=msgs[-1].text + "\n" + line)
    return msgs
