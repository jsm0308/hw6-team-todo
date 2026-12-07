"""SQLite 저장소. Docker volume에 두어 재배포 뒤에도 팀원 명단·발송 기록·통계가 남는다."""
import json
import sqlite3
from pathlib import Path

from teamtodo.llm import Stats
from teamtodo.validate import Member

SCHEMA = """
CREATE TABLE IF NOT EXISTS roster (pos INTEGER PRIMARY KEY, name TEXT NOT NULL, aliases TEXT NOT NULL, email TEXT);
CREATE TABLE IF NOT EXISTS sent (chat_id TEXT NOT NULL, email TEXT NOT NULL, at TEXT DEFAULT CURRENT_TIMESTAMP,
                                 PRIMARY KEY (chat_id, email));
CREATE TABLE IF NOT EXISTS runs (id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id TEXT NOT NULL, source TEXT NOT NULL,
                                 tasks TEXT NOT NULL, at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS counters (name TEXT PRIMARY KEY, value INTEGER NOT NULL);
"""
COUNTERS = ("llm_calls", "llm_failures", "fallbacks", "discarded")


class Store:
    def __init__(self, path, timeout: float = 5.0):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, timeout=timeout, check_same_thread=False)
        self.db.executescript(SCHEMA)

    def close(self):
        self.db.close()

    def ping(self) -> bool:
        """읽기만이 아니라 쓰기 잠금까지 잡아 본다. 권한·잠금 문제로 쓸 수 없으면 False."""
        try:
            self.db.execute("BEGIN IMMEDIATE")
            self.db.execute("ROLLBACK")
            return True
        except sqlite3.Error:
            if self.db.in_transaction:
                self.db.rollback()
            return False

    def save_roster(self, roster: list[Member]):
        with self.db:
            self.db.execute("DELETE FROM roster")
            self.db.executemany("INSERT INTO roster VALUES (?, ?, ?, ?)",
                                [(i, m.name, json.dumps(m.aliases, ensure_ascii=False), m.email)
                                 for i, m in enumerate(roster)])

    def load_roster(self) -> list[Member]:
        rows = self.db.execute("SELECT name, aliases, email FROM roster ORDER BY pos")
        return [Member(name, tuple(json.loads(aliases)), email) for name, aliases, email in rows]

    def mark_sent(self, chat_id: str, email: str):
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO sent (chat_id, email) VALUES (?, ?)", (chat_id, email))

    def sent_pairs(self) -> set:
        return set(self.db.execute("SELECT chat_id, email FROM sent"))

    def add_stats(self, stats: Stats, discarded: int):
        values = {"llm_calls": stats.llm_calls, "llm_failures": stats.llm_failures,
                  "fallbacks": stats.fallbacks, "discarded": discarded}
        with self.db:
            self.db.executemany("INSERT INTO counters VALUES (?, ?) "
                                "ON CONFLICT(name) DO UPDATE SET value = value + excluded.value",
                                list(values.items()))

    def save_run(self, chat_id: str, source: str, tasks: list):
        with self.db:
            self.db.execute("INSERT INTO runs (chat_id, source, tasks) VALUES (?, ?, ?)",
                            (chat_id, source, json.dumps(tasks, ensure_ascii=False, default=str)))

    def totals(self) -> dict:
        counters = dict(self.db.execute("SELECT name, value FROM counters"))
        runs = self.db.execute("SELECT COUNT(*) FROM runs").fetchone()[0]
        return {"runs": runs} | {name: counters.get(name, 0) for name in COUNTERS}
