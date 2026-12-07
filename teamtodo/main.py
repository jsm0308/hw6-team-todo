"""uvicorn 진입점: 환경변수에서 LLM·메일 설정을 읽어 앱을 만든다."""
import os

from teamtodo.mailer import smtp_sender_from_env
from teamtodo.web import create_app

env = dict(os.environ)
app = create_app(env, db_path=env.get("DB_PATH") or "data/app.db", send=smtp_sender_from_env(env))
