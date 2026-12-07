"""FastAPI 화면과 /health."""
from fastapi import FastAPI


def create_app(env: dict, db_path, call=None, send=None) -> FastAPI:
    return FastAPI()
