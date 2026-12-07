"""SMTP로 메일을 보낸다. SMTP 연결 함수는 주입받아 테스트에서는 가짜를 넣는다."""


def smtp_sender_from_env(env: dict, smtp_factory=None):
    return None
