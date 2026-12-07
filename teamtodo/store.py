"""SQLite 저장소. Docker volume에 두어 재배포 뒤에도 팀원 명단·발송 기록·통계가 남는다."""
from teamtodo.llm import Stats
from teamtodo.validate import Member


class Store:
    def __init__(self, path):
        self.path = path

    def close(self): ...

    def ping(self) -> bool:
        return False

    def save_roster(self, roster: list[Member]): ...

    def load_roster(self) -> list[Member]:
        return []

    def mark_sent(self, chat_id: str, email: str): ...

    def sent_pairs(self) -> set:
        return set()

    def add_stats(self, stats: Stats, discarded: int): ...

    def save_run(self, chat_id: str, source: str, tasks: list): ...

    def totals(self) -> dict:
        return {}
