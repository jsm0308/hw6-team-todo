import json

from fastapi.testclient import TestClient

from teamtodo.web import create_app

CHAT = """\
--------------- 2026년 12월 7일 월요일 ---------------
[장승민] [오후 3:12] 데이터 검사는 내가 내일까지 할게
[이건] [오후 3:13] @장승민 회의록 정리 모레까지 부탁해
"""
ROSTER = "장승민 | 승민 | me@gmail.com\n이건 | 건 | me@khu.ac.kr\n이신형 | 신형 |"


def client(tmp_path, env=None, call=None, send=None):
    env = {"APP_VERSION": "abc123"} | (env or {})
    # 서비스는 127.0.0.1로만 접근한다(Host 검사). TestClient 기본 Host인 testserver 대신 로컬 주소를 쓴다.
    return TestClient(create_app(env, db_path=tmp_path / "app.db", call=call, send=send), base_url="http://127.0.0.1:10006")


def test_health_reports_db_llm_mail_and_version(tmp_path):
    body = client(tmp_path).get("/health").json()
    assert body["status"] == "ok" and body["db"] == "ok"
    assert body["version"] == "abc123"
    assert body["llm"] == "fallback_only" and body["email"] == "preview_only"
    assert body["stats"]["runs"] == 0


def test_health_never_contains_secrets(tmp_path):
    env = {"FACTCHAT_API_KEY": "sk-secret-1", "SMTP_PASSWORD": "pw-secret-2"}
    text = client(tmp_path, env=env, call=lambda p: "").get("/health").text
    assert "sk-secret-1" not in text and "pw-secret-2" not in text
    assert json.loads(text)["llm"] == "configured"


def test_roster_form_saves_members(tmp_path):
    c = client(tmp_path)
    c.post("/roster", data={"roster": ROSTER})
    page = c.get("/").text
    assert "이신형" in page and "me@khu.ac.kr" in page


def test_extract_shows_tasks_per_person_and_mail_previews(tmp_path):
    c = client(tmp_path)
    c.post("/roster", data={"roster": ROSTER})
    page = c.post("/extract", data={"chat": CHAT}).text
    assert "데이터 검사" in page and "회의록 정리" in page
    assert "규칙 기반" in page  # LLM 없이 대체 동작으로 처리됨을 보여 준다
    assert "[팀플 할 일] 장승민님 2건" in page
    assert c.get("/health").json()["stats"]["fallbacks"] == 1


def test_send_without_mail_settings_only_previews(tmp_path):
    sent = []
    c = client(tmp_path, send=lambda *a: sent.append(a))
    c.post("/roster", data={"roster": ROSTER})
    c.post("/extract", data={"chat": CHAT})
    page = c.post("/send", data={"chat": CHAT}).text
    assert sent == [] and "send_disabled" in page


def test_send_with_mail_settings_sends_once_per_address(tmp_path):
    sent = []
    env = {"EMAIL_SEND_ENABLED": "1", "SMTP_USER": "me@gmail.com", "SMTP_PASSWORD": "x"}
    c = client(tmp_path, env=env, send=lambda to, s, b: sent.append(to))
    c.post("/roster", data={"roster": ROSTER})
    c.post("/send", data={"chat": CHAT})
    page = c.post("/send", data={"chat": CHAT}).text
    assert sent == ["me@gmail.com"]  # 이건은 이 대화에 할 일이 없고, 두 번째 요청은 already_sent
    assert "already_sent" in page
