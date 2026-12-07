FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DB_PATH=/app/data/app.db

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 데이터는 named volume(/app/data)에 둔다. 새 volume은 이 폴더의 소유자를 물려받고,
# 기존 volume 파일(uid 1000)과 맞도록 uid를 고정한다.
RUN useradd --create-home --uid 1000 app && mkdir -p /app/data && chown app /app/data
COPY teamtodo ./teamtodo
USER app

EXPOSE 8000
CMD ["uvicorn", "teamtodo.main:app", "--host", "0.0.0.0", "--port", "8000"]
