"""서브에이전트 보안·배포 리뷰에서 재현된 웹·저장소 결함."""
import sqlite3

from fastapi.testclient import TestClient

from teamtodo.store import Store
from teamtodo.web import create_app

LOCAL = "http://127.0.0.1:10006"
ROSTER = "장승민 | 승민 | me@gmail.com"
CHAT = """\
--------------- 2026년 12월 7일 월요일 ---------------
[장승민] [오후 3:12] 데이터 검사는 내가 내일까지 할게
"""
MAIL_ON = {"EMAIL_SEND_ENABLED": "1", "SMTP_USER": "me@gmail.com", "SMTP_PASSWORD": "x"}


def client(tmp_path, env=None, send=None):
    app = create_app({"APP_VERSION": "v"} | (env or {}), db_path=tmp_path / "app.db", send=send)
    return TestClient(app, base_url=LOCAL)


# 보안 1: 다른 사이트의 폼이 명단을 바꾸고 메일을 보내게 할 수 있음(CSRF)
def test_cross_site_post_is_rejected_and_changes_nothing(tmp_path):
    sent = []
    c = client(tmp_path, env=MAIL_ON, send=lambda *a: sent.append(a))
    c.post("/roster", data={"roster": ROSTER})
    r = c.post("/roster", data={"roster": "공격자 | | victim@x.com"}, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
    r = c.post("/send", data={"chat": CHAT}, headers={"Sec-Fetch-Site": "cross-site"})
    assert r.status_code == 403 and sent == []
    assert "victim@x.com" not in c.get("/").text


def test_same_origin_post_is_allowed(tmp_path):
    c = client(tmp_path)
    r = c.post("/roster", data={"roster": ROSTER}, headers={"Origin": LOCAL, "Sec-Fetch-Site": "same-origin"},
               follow_redirects=False)
    assert r.status_code == 303


# 보안 3: Host 검사가 없어 DNS 리바인딩으로 명단을 읽을 수 있음
def test_unknown_host_is_rejected(tmp_path):
    assert client(tmp_path).get("/", headers={"Host": "evil.example"}).status_code == 400


# 보안 4: 이메일 칸에 여러 주소를 넣으면 명단 검사를 통과해 대량 발송됨
def test_roster_email_must_be_exactly_one_address(tmp_path):
    c = client(tmp_path)
    c.post("/roster", data={"roster": "가 | | a@x.com, b@y.com\n나 | | not-an-email\n다 | | ok@z.com"})
    page = c.get("/").text
    assert "b@y.com" not in page and "not-an-email" not in page and "ok@z.com" in page


# 보안 6: 대화 크기 제한이 없음
def test_oversized_chat_is_rejected_before_any_processing(tmp_path):
    c = client(tmp_path)
    r = c.post("/extract", data={"chat": "가" * 200_001})
    assert r.status_code == 413
    assert c.get("/health").json()["stats"]["runs"] == 0


# 배포 4: /health가 DB에 쓸 수 있는지 확인하지 않음
def test_ping_fails_when_the_database_cannot_be_written(tmp_path):
    db = tmp_path / "app.db"
    s = Store(db, timeout=0.1)
    blocker = sqlite3.connect(db)
    blocker.execute("BEGIN EXCLUSIVE")
    try:
        assert s.ping() is False
    finally:
        blocker.rollback()
    assert s.ping() is True
