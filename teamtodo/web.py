"""FastAPI 화면과 /health."""
import re
from dataclasses import asdict
from datetime import date
from html import escape
from urllib.parse import urlsplit

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from teamtodo.llm import Stats, client_from_env
from teamtodo.outbox import Planned, build_digest, deliver, plan_emails, recipients_for, sending_enabled
from teamtodo.service import Outcome, process_chat
from teamtodo.store import Store
from teamtodo.validate import Member

REASONS = {
    "no_evidence": "근거 문장이 대화에 없음", "unknown_assignee": "명단에 없는 담당자",
    "bad_due": "말한 날보다 앞선 마감", "bad_format": "형식 오류",
    "unknown_dep": "없는 선행 업무", "cycle": "순환하는 선행 관계", "schedule_conflict": "선행 업무보다 마감이 빠름",
}


MAX_CHAT_CHARS = 200_000
EMAIL = re.compile(r"[^@\s,;<>\"']+@[^@\s,;<>\"']+\.[^@\s,;<>\"']+")


def parse_roster(text: str) -> list[Member]:
    """한 줄에 한 명: '이름 | 별명, 별명 | 이메일'."""
    members = []
    for line in text.splitlines():
        parts = [p.strip() for p in line.split("|")] + ["", ""]
        if not parts[0]:
            continue
        aliases = tuple(a for a in parts[1].replace(",", " ").split() if a)
        email = parts[2] if EMAIL.fullmatch(parts[2]) else None  # 주소는 정확히 하나만
        members.append(Member(parts[0], aliases, email))
    return members


def roster_text(roster: list[Member]) -> str:
    return "\n".join(f"{m.name} | {', '.join(m.aliases)} | {m.email or ''}" for m in roster)


def create_app(env: dict, db_path, call=None, send=None) -> FastAPI:
    app = FastAPI(title="팀플 할 일 추출기")
    hosts = [h.strip() for h in (env.get("ALLOWED_HOSTS") or "127.0.0.1,localhost").split(",") if h.strip()]

    @app.middleware("http")
    async def reject_cross_site_posts(request: Request, call_next):
        """다른 사이트의 폼이 명단을 바꾸거나 메일을 보내게 하지 못하게 한다(CSRF)."""
        if request.method == "POST":
            origin = request.headers.get("origin")
            if request.headers.get("sec-fetch-site") in ("cross-site", "same-site") or                     (origin is not None and urlsplit(origin).hostname not in hosts):
                return PlainTextResponse("cross-site request rejected", status_code=403)
        return await call_next(request)

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)  # DNS 리바인딩 방지
    store = Store(db_path)
    call = call if call is not None else client_from_env(env)
    can_send = sending_enabled(env) and send is not None
    version = env.get("APP_VERSION") or "dev"

    def run(chat: str) -> Outcome:
        if len(chat) > MAX_CHAT_CHARS:
            raise HTTPException(413, "대화가 너무 깁니다.")
        roster, stats = store.load_roster(), Stats()
        out = process_chat(chat, roster, call, stats)
        store.add_stats(stats, discarded=sum(out.discarded.values()))
        store.save_run(out.chat_id, out.source, [asdict(t) for t in out.tasks])
        return out

    def page(chat: str = "", out: Outcome | None = None, plans: list[Planned] | None = None) -> HTMLResponse:
        roster = store.load_roster()
        parts = [f"""<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>팀플 할 일 추출기</title>
<style>{CSS}</style></head><body><main>
<h1>팀플 할 일 추출기</h1>
<p class="status">LLM: {'ChatKHU 연결' if call else '규칙 기반만 사용(키 없음)'} · 메일: {'실제 발송' if can_send else '미리보기만'} · 버전 {escape(version)}</p>
<section><h2>팀원 명단</h2><form method="post" action="/roster">
<textarea name="roster" rows="4" placeholder="이름 | 별명, 별명 | 이메일">{escape(roster_text(roster))}</textarea>
<button>명단 저장</button></form></section>
<section><h2>단톡방 대화</h2><form method="post">
<textarea name="chat" rows="10" placeholder="카카오톡 PC → 대화 내보내기 텍스트를 붙여 넣기">{escape(chat)}</textarea>
<button formaction="/extract">할 일 뽑기</button> <button formaction="/send">팀원에게 메일 보내기</button></form></section>"""]
        if out:
            parts.append(render_outcome(out, roster))
        if plans is not None:
            parts.append("<section><h2>메일 처리 결과</h2><ul>" + "".join(
                f"<li><code>{escape(p.to)}</code> — {escape(p.action)} {escape(p.reason)}</li>" for p in plans) + "</ul></section>")
        t = store.totals()
        parts.append(f"<footer>누적: 처리 {t['runs']}회 · LLM 호출 {t['llm_calls']} · 실패 {t['llm_failures']} · "
                     f"대체 {t['fallbacks']} · 버린 항목 {t['discarded']}</footer></main></body></html>")
        return HTMLResponse("".join(parts))

    @app.get("/", response_class=HTMLResponse)
    def index():
        return page()

    @app.post("/roster")
    def save_roster(roster: str = Form("")):
        store.save_roster(parse_roster(roster))
        return RedirectResponse("/", status_code=303)

    @app.post("/extract", response_class=HTMLResponse)
    def extract(chat: str = Form("")):
        return page(chat, run(chat))

    @app.post("/send", response_class=HTMLResponse)
    def send_mail(chat: str = Form("")):
        out, roster = run(chat), store.load_roster()
        members, _ = recipients_for(out.tasks, roster)
        digests = {m.email.lower(): build_digest(m, out.tasks) for m in members}
        sent = store.sent_pairs()
        plans = plan_emails(out.chat_id, list(digests), roster, sent, can_send)
        before = set(sent)
        result = deliver(plans, digests, send, out.chat_id, sent) if can_send else plans
        for chat_id, email in sent - before:
            store.mark_sent(chat_id, email)
        return page(chat, out, result)

    @app.get("/health")
    def health():
        db_ok = store.ping()
        body = {"status": "ok" if db_ok else "degraded", "db": "ok" if db_ok else "error", "version": version,
                "llm": "configured" if call else "fallback_only",
                "email": "enabled" if can_send else "preview_only",
                "stats": store.totals() if db_ok else {}}
        return JSONResponse(body, status_code=200 if db_ok else 503)

    return app


def render_outcome(out: Outcome, roster: list[Member]) -> str:
    by_id = {t.id: t for t in out.tasks}
    src = "ChatKHU가 추출" if out.source == "llm" else "규칙 기반 추출(LLM 미사용 또는 실패)"
    html = [f"<section><h2>할 일 로드맵</h2><p class='src'>{src} · 할 일 {len(out.tasks)}건</p>"]
    if out.discarded:
        html.append("<p class='warn'>버린 항목: " + ", ".join(
            f"{REASONS.get(k, k)} {v}건" for k, v in out.discarded.items()) + "</p>")
    if out.issues:
        html.append("<ul class='warn'>" + "".join(
            f"<li>{escape(i.task)} → {escape(i.other)}: {REASONS.get(i.code, i.code)}</li>" for i in out.issues) + "</ul>")
    html.append("<div class='lanes'>")
    for m in roster:
        mine = sorted((t for t in out.tasks if t.who == m.name), key=lambda t: (t.due or date.max, t.id))
        if not mine:
            continue
        html.append(f"<div class='lane'><h3>{escape(m.name)}</h3>")
        for t in mine:
            deps = ", ".join(f"{by_id[d].title}({by_id[d].who})" for d in t.deps if d in by_id)
            html.append(f"<article><b>{escape(t.title)}</b><span>{t.start:%m/%d} → "
                        f"{t.due.strftime('%m/%d') if t.due else '기한 없음'}</span>"
                        + (f"<small>선행: {escape(deps)}</small>" if deps else "")
                        + f"<q>{escape(t.evidence)}</q></article>")
        html.append("</div>")
    html.append("</div></section><section><h2>메일 미리보기</h2>")
    members, no_email = recipients_for(out.tasks, roster)
    for m in members:
        subject, body = build_digest(m, out.tasks)
        html.append(f"<details><summary>{escape(m.email)} — {escape(subject)}</summary><pre>{escape(body)}</pre></details>")
    if no_email:
        html.append(f"<p class='muted'>메일 주소 없음: {escape(', '.join(no_email))}</p>")
    return "".join(html) + "</section>"


CSS = """
:root{--bg:#f7f7f5;--fg:#1d1d1b;--muted:#6b6b66;--card:#fff;--line:#deded8;--accent:#2f6f5e;--warn:#a6461a}
@media (prefers-color-scheme:dark){:root{--bg:#171716;--fg:#ececea;--muted:#9a9a94;--card:#222220;--line:#363633;--accent:#7cc4ad;--warn:#f0a07a}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 system-ui,'Malgun Gothic',sans-serif}
main{max-width:960px;margin:0 auto;padding:24px 16px}h1{margin:0 0 4px}h2{font-size:1.05rem;margin:28px 0 8px}
.status,.src,.muted,footer{color:var(--muted);font-size:.9rem}.warn{color:var(--warn)}
textarea{width:100%;font:13px/1.5 ui-monospace,Consolas,monospace;padding:8px;border:1px solid var(--line);border-radius:6px;background:var(--card);color:var(--fg)}
button{margin-top:6px;padding:7px 14px;border:0;border-radius:6px;background:var(--accent);color:var(--bg);cursor:pointer}
.lanes{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px}
.lane{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px}.lane h3{margin:0 0 8px;font-size:1rem}
article{border-left:3px solid var(--accent);padding:4px 8px;margin:6px 0;display:flex;flex-direction:column;gap:2px}
article span,article small{color:var(--muted);font-size:.85rem}q{font-size:.82rem;color:var(--muted)}
pre{white-space:pre-wrap;background:var(--card);border:1px solid var(--line);padding:8px;border-radius:6px}footer{margin-top:32px}
"""
