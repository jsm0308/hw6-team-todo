"""누구에게 어떤 메일을 보낼지 정한다. 실제 전송은 mailer가 한다."""
from dataclasses import dataclass, replace
from datetime import date

from teamtodo.validate import Member, Task


@dataclass(frozen=True)
class Planned:
    to: str
    action: str  # send | preview | skip | sent
    reason: str = ""


def sending_enabled(env: dict) -> bool:
    return env.get("EMAIL_SEND_ENABLED") == "1" and bool((env.get("SMTP_USER") or "").strip()) \
        and bool((env.get("SMTP_PASSWORD") or "").strip())


def recipients_for(tasks: list[Task], roster: list[Member]) -> tuple[list[Member], list[str]]:
    owners = {t.who for t in tasks}
    involved = [m for m in roster if m.name in owners]
    return [m for m in involved if m.email], [m.name for m in involved if not m.email]


def plan_emails(chat_id: str, emails: list[str], roster: list[Member], sent: set, enabled: bool) -> list[Planned]:
    allowed = {m.email.strip().lower() for m in roster if m.email}
    plans, seen = [], set()
    for raw in emails:
        to = raw.strip().lower()
        if to in seen:
            continue
        seen.add(to)
        if to not in allowed:
            plans.append(Planned(to, "skip", "not_in_roster"))
        elif (chat_id, to) in sent:
            plans.append(Planned(to, "skip", "already_sent"))
        elif not enabled:
            plans.append(Planned(to, "preview", "send_disabled"))
        else:
            plans.append(Planned(to, "send"))
    return plans


def _due(t: Task) -> str:
    return f"{t.due:%m/%d}" if t.due else "기한 없음"


def build_digest(member: Member, tasks: list[Task]) -> tuple[str, str]:
    by_id = {t.id: t for t in tasks}
    mine = sorted((t for t in tasks if t.who == member.name), key=lambda t: (t.due or date.max, t.id))
    lines = [f"{member.name}님의 팀플 할 일입니다.", ""]
    for t in mine:
        lines.append(f"- [{_due(t)}] {t.title}")
        waits = [by_id[d] for d in t.deps if d in by_id]
        if waits:
            lines.append("    먼저 끝나야 함: " + ", ".join(f"{w.title}({w.who})" for w in waits))
        blocked = [s for s in tasks if t.id in s.deps]
        if blocked:
            lines.append("    내 업무를 기다림: " + ", ".join(f"{s.title}({s.who})" for s in blocked))
        lines += [f"    · {s}" for s in t.steps]
    return f"[팀플 할 일] {member.name}님 {len(mine)}건", "\n".join(lines)


def deliver(plans: list[Planned], digests: dict, send, chat_id: str, sent: set) -> list[Planned]:
    out = []
    for p in plans:
        if p.action != "send":
            out.append(p)
            continue
        try:
            send(p.to, *digests[p.to])
        except Exception:
            out.append(replace(p, action="skip", reason="send_failed"))
            continue
        sent.add((chat_id, p.to))
        out.append(replace(p, action="sent"))
    return out
