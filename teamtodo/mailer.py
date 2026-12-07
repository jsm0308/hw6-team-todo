"""SMTP로 메일을 보낸다. SMTP 연결 함수는 주입받아 테스트에서는 가짜를 넣는다."""
import smtplib
from email.message import EmailMessage

from teamtodo.outbox import sending_enabled


def smtp_sender_from_env(env: dict, smtp_factory=None):
    if not sending_enabled(env):
        return None
    factory = smtp_factory or smtplib.SMTP
    host, port = env.get("SMTP_HOST") or "smtp.gmail.com", int(env.get("SMTP_PORT") or 587)
    user, password = env["SMTP_USER"].strip(), env["SMTP_PASSWORD"]
    sender = env.get("SMTP_FROM") or user

    def send(to: str, subject: str, body: str):
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = sender, to, subject
        msg.set_content(body)
        with factory(host, port, timeout=20) as smtp:
            smtp.starttls()
            smtp.login(user, password)
            smtp.send_message(msg)
    return send
