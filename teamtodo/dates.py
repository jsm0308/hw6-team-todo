"""대화 속 기한 표현("내일까지", "금요일까지")을 날짜로 바꾼다. 기준일은 그 말을 한 메시지의 날짜다."""
from datetime import date


def resolve_due(text, ref: date) -> date | None:
    return None
