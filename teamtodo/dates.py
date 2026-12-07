"""대화 속 기한 표현("내일까지", "금요일까지")을 날짜로 바꾼다. 기준일은 그 말을 한 메시지의 날짜다."""
import re
from datetime import date, timedelta

WEEKDAYS = "월화수목금토일"
DAY_WORDS = {"오늘": 0, "내일": 1, "모레": 2}
TIME_OF_DAY = re.compile(r"\s+(?:(?:오전|오후|아침|점심|저녁|밤|새벽|낮)(?:\s*\d{1,2}\s*시(?:\s*\d{1,2}\s*분)?)?|\d{1,2}\s*시(?:\s*\d{1,2}\s*분)?)(?:\s*(?:전|쯤))?$")


def _safe_date(y: int, m: int, d: int) -> date | None:
    try:
        return date(y, m, d)
    except ValueError:
        return None


def resolve_due(text, ref: date) -> date | None:
    if not isinstance(text, str):
        return None
    s = TIME_OF_DAY.sub("", text.strip().removesuffix("까지").strip())
    if s in DAY_WORDS:
        return ref + timedelta(days=DAY_WORDS[s])
    if m := re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", s):
        return _safe_date(int(m[1]), int(m[2]), int(m[3]))
    if m := re.fullmatch(r"(\d{1,2})\s*(?:/|월)\s*(\d{1,2})\s*일?", s):
        due = _safe_date(ref.year, int(m[1]), int(m[2]))
        if due and (ref - due).days > 180:  # 연말에 말한 "1/5"는 다음 해
            due = _safe_date(ref.year + 1, int(m[1]), int(m[2]))
        return due
    if m := re.fullmatch(r"(이번\s*주|다음\s*주)?\s*([월화수목금토일])요일", s):
        target = WEEKDAYS.index(m[2])
        monday = ref - timedelta(days=ref.weekday())
        if m[1] and m[1].startswith("다음"):
            return monday + timedelta(weeks=1, days=target)
        if m[1]:  # "이번 주"는 이미 지났어도 이번 주 그 요일
            return monday + timedelta(days=target)
        return ref + timedelta(days=(target - ref.weekday()) % 7)
    return None
