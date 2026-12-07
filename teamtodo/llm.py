"""ChatKHU(OpenAI 호환)로 할 일을 뽑는다. 네트워크 함수는 주입받고, 실패하면 규칙 기반 추출로 대체한다."""
import json
import re
from dataclasses import dataclass
from typing import Callable

from teamtodo.chatlog import Message
from teamtodo.validate import Member

Call = Callable[[list[dict]], str]

DEFAULT_BASE_URL = "https://factchat-cloud.mindlogic.ai/v1/gateway"
DEFAULT_MODEL = "gpt-5.6-luna"

SYSTEM = """팀플 단톡방 대화에서 누가 무엇을 언제까지 하기로 했는지 할 일만 뽑는다.
JSON 객체 하나로만 답한다: {"tasks": [{"id": "T1", "who": "팀원 이름", "title": "짧은 업무 이름",
"due_text": "대화에 나온 기한 표현 그대로(없으면 null)", "deps": ["먼저 끝나야 하는 업무 id"],
"why": "목적 한 줄", "steps": ["세부 할 일"], "evidence": "근거 메시지 문장을 그대로 복사"}]}
- who는 아래 팀원 이름 중 하나만 쓴다.
- evidence는 대화 원문을 한 글자도 바꾸지 말고 복사한다.
- 날짜를 계산하지 말고 due_text에 들은 그대로 적는다."""

DUE = r"(?:(?:이번|다음)\s*주\s*)?(?:[월화수목금토일]요일|오늘|내일|모레|\d{1,2}/\d{1,2}|\d{1,2}월\s*\d{1,2}일)까지"
SELF_VERB = re.compile(r"\s*(?:할게요?|할께요?|맡을게요?|만들게요?|하겠습니다|맡겠습니다)\s*[.!~]*$")
ASK_VERB = re.compile(r"\s*(?:부탁해요?|부탁드립니다|해\s?줘|해\s?주세요)\s*[.!~]*$")
MENTION = re.compile(r"^@(\S+)\s+(.+)$", re.S)


@dataclass
class Stats:
    llm_calls: int = 0
    llm_failures: int = 0
    fallbacks: int = 0


def build_prompt(messages: list[Message], roster: list[Member]) -> list[dict]:
    names = ", ".join(m.name + (f"({'/'.join(m.aliases)})" if m.aliases else "") for m in roster)
    chat = "\n".join(f"[{m.idx}] {m.speaker} ({m.at:%Y-%m-%d %H:%M}): {m.text}" for m in messages)
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"팀원: {names}\n\n대화:\n{chat}"}]


def parse_reply(text) -> list | None:
    if not isinstance(text, str):
        return None
    text = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", text.strip())
    try:
        data = json.loads(text)
    except ValueError:
        return None
    if isinstance(data, dict):
        data = data.get("tasks")
    return data if isinstance(data, list) else None


def _clean_title(text: str) -> str:
    text = re.sub(r"(?:^|\s)(?:내가|나는|나도|제가|저는|저도)(?=\s|$)", " ", text)
    text = " ".join(text.split())
    return re.sub(r"(?<=\S)(?:은|는|을|를)$", "", text)


def rule_extract(messages: list[Message]) -> list[dict]:
    """'@이름 ~ 부탁해'는 언급된 사람, '~ 할게'는 말한 사람의 할 일로 본다."""
    items = []
    for m in messages:
        body = " ".join(m.text.split())
        due = re.search(DUE, body)
        rest = (body[:due.start()] + " " + body[due.end():]) if due else body
        if (mention := MENTION.match(rest.strip())) and ASK_VERB.search(mention[2]):
            who, title = mention[1], ASK_VERB.sub("", mention[2])
        elif SELF_VERB.search(rest):
            who, title = m.speaker, SELF_VERB.sub("", rest)
        else:
            continue
        title = _clean_title(title)
        if title:
            items.append({"id": f"R{m.idx}", "who": who, "title": title,
                          "due_text": due[0] if due else None, "evidence": body})
    return items


def extract_tasks(messages: list[Message], roster: list[Member], call: Call | None, stats: Stats) -> tuple[list, str]:
    if call is not None:
        prompt = build_prompt(messages, roster)
        for _ in range(2):
            stats.llm_calls += 1
            try:
                items = parse_reply(call(prompt))
            except Exception:
                items = None
            if items is not None:
                return items, "llm"
            stats.llm_failures += 1
    stats.fallbacks += 1
    return rule_extract(messages), "fallback"


def make_chatkhu_call(api_key: str, base_url: str, model: str, timeout: float, post) -> Call:
    def call(prompt: list[dict]) -> str:
        reply = post(f"{base_url.rstrip('/')}/chat/completions",
                     {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                     {"model": model, "messages": prompt}, timeout)
        return reply["choices"][0]["message"]["content"]
    return call


def urllib_post(url: str, headers: dict, body: dict, timeout: float) -> dict:
    import urllib.request
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as res:
        return json.load(res)


def client_from_env(env: dict, post=None) -> Call | None:
    key = (env.get("FACTCHAT_API_KEY") or "").strip()
    if not key:
        return None
    return make_chatkhu_call(key, env.get("FACTCHAT_BASE_URL") or DEFAULT_BASE_URL,
                             env.get("FACTCHAT_MODEL") or DEFAULT_MODEL,
                             float(env.get("FACTCHAT_TIMEOUT") or 40), post or urllib_post)
