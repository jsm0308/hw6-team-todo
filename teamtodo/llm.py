"""ChatKHU(OpenAI 호환)로 할 일을 뽑는다. 네트워크 함수는 주입받고, 실패하면 규칙 기반 추출로 대체한다."""
from dataclasses import dataclass
from typing import Callable

from teamtodo.chatlog import Message
from teamtodo.validate import Member

Call = Callable[[list[dict]], str]


@dataclass
class Stats:
    llm_calls: int = 0
    llm_failures: int = 0
    fallbacks: int = 0


def build_prompt(messages: list[Message], roster: list[Member]) -> list[dict]:
    return []


def parse_reply(text) -> list | None:
    return None


def rule_extract(messages: list[Message]) -> list[dict]:
    return []


def extract_tasks(messages: list[Message], roster: list[Member], call: Call | None, stats: Stats) -> tuple[list, str]:
    return [], ""


def make_chatkhu_call(api_key: str, base_url: str, model: str, timeout: float, post) -> Call:
    def call(prompt: list[dict]) -> str:
        return ""
    return call


def client_from_env(env: dict, post=None) -> Call | None:
    return None
