from teamtodo.mailer import smtp_sender_from_env

ENV = {"EMAIL_SEND_ENABLED": "1", "SMTP_USER": "me@gmail.com", "SMTP_PASSWORD": "app-pw"}


class FakeSMTP:
    log = []

    def __init__(self, host, port, timeout):
        FakeSMTP.log.append(("connect", host, port, timeout))

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        FakeSMTP.log.append(("close",))

    def starttls(self):
        FakeSMTP.log.append(("starttls",))

    def login(self, user, password):
        FakeSMTP.log.append(("login", user, password))

    def send_message(self, msg):
        FakeSMTP.log.append(("send", msg["From"], msg["To"], msg["Subject"], msg.get_content().strip()))


def test_no_sender_when_sending_is_not_enabled():
    assert smtp_sender_from_env({}, FakeSMTP) is None
    assert smtp_sender_from_env(ENV | {"EMAIL_SEND_ENABLED": "0"}, FakeSMTP) is None


def test_sender_uses_gmail_tls_login_and_builds_the_message():
    FakeSMTP.log = []
    send = smtp_sender_from_env(ENV, FakeSMTP)
    send("me@khu.ac.kr", "[팀플 할 일] 이건님 1건", "본문")
    assert FakeSMTP.log == [
        ("connect", "smtp.gmail.com", 587, 20),
        ("starttls",),
        ("login", "me@gmail.com", "app-pw"),
        ("send", "me@gmail.com", "me@khu.ac.kr", "[팀플 할 일] 이건님 1건", "본문"),
        ("close",),
    ]


def test_host_port_and_from_can_be_overridden():
    FakeSMTP.log = []
    env = ENV | {"SMTP_HOST": "smtp.example.com", "SMTP_PORT": "2525", "SMTP_FROM": "bot@example.com"}
    smtp_sender_from_env(env, FakeSMTP)("a@b.c", "s", "b")
    assert FakeSMTP.log[0] == ("connect", "smtp.example.com", 2525, 20)
    assert FakeSMTP.log[3][1] == "bot@example.com"
