"""누구에게 어떤 메일을 보낼지 정한다. 실제 전송은 mailer가 한다."""
from dataclasses import dataclass

from teamtodo.validate import Member, Task


@dataclass(frozen=True)
class Planned:
    to: str
    action: str  # send | preview | skip
    reason: str = ""


def sending_enabled(env: dict) -> bool:
    return False


def recipients_for(tasks: list[Task], roster: list[Member]) -> tuple[list[Member], list[str]]:
    return [], []


def plan_emails(chat_id: str, emails: list[str], roster: list[Member], sent: set, enabled: bool) -> list[Planned]:
    return []


def build_digest(member: Member, tasks: list[Task]) -> tuple[str, str]:
    return "", ""


def deliver(plans: list[Planned], digests: dict, send, chat_id: str, sent: set) -> list[Planned]:
    return []
