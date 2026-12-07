# 팀플 할 일 추출기

팀플 단톡방 대화를 붙여 넣으면 **누가 무엇을 언제까지 하기로 했는지** 할 일 카드로 뽑고, 사람별 로드맵으로 보여 준 뒤 각 팀원에게 자기 할 일을 메일로 보냅니다.

- LLM(ChatKHU)은 대화에서 할 일을 뽑는 **한 가지 일**만 합니다.
- LLM이 낸 결과는 그대로 믿지 않습니다. 근거 문장·담당자·기한·선행 관계를 규칙으로 검증하고, 통과한 것만 보여 줍니다.
- LLM이 없거나 실패해도 규칙 기반 추출로 서비스가 계속 동작합니다.

오픈소스SW개발방법및도구 HW6(Product-Level Development with TDD) 과제입니다. 개발 계획은 [docs/PLAN.md](docs/PLAN.md), 에이전트 규칙은 [AGENTS.md](AGENTS.md)에 있습니다.

## 사용 방법

1. **팀원 명단**에 한 줄에 한 명씩 `이름 | 별명, 별명 | 이메일`을 입력하고 저장합니다. 이메일은 비워도 됩니다.
2. 카카오톡 PC에서 단톡방 **대화 내보내기**로 받은 텍스트를 붙여 넣습니다.
3. **할 일 뽑기**: 사람별 할 일, 선행 업무, 버린 항목과 그 이유, 메일 미리보기를 보여 줍니다.
4. **팀원에게 메일 보내기**: 발송 설정이 켜져 있으면 명단의 주소로 사람별 요약을 보냅니다. 같은 대화를 같은 사람에게 두 번 보내지 않습니다.

대화 예시 형식:

```
--------------- 2026년 12월 7일 월요일 ---------------
[장승민] [오후 3:12] 데이터 검사는 내가 내일까지 할게
[이건] [오후 3:13] @이신형 보고서 초안 금요일까지 부탁해
```

## 로컬 실행

Python 3.11 이상이 필요합니다.

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements-dev.txt   # macOS/Linux: .venv/bin/python
.venv/Scripts/python -m uvicorn teamtodo.main:app --reload
```

브라우저에서 http://127.0.0.1:8000 을 엽니다. 키를 넣지 않으면 규칙 기반 추출과 메일 미리보기만 동작합니다.

Docker로 실행:

```bash
docker build -t hw6-team-todo .
docker run -p 127.0.0.1:8000:8000 -v hw6-team-todo-data:/app/data hw6-team-todo
```

### 환경변수

| 이름 | 용도 | 없으면 |
|---|---|---|
| `FACTCHAT_API_KEY` | ChatKHU 키 | 규칙 기반 추출만 사용 |
| `FACTCHAT_BASE_URL`, `FACTCHAT_MODEL` | 게이트웨이 주소·모델 | `https://factchat-cloud.mindlogic.ai/v1/gateway`, `gpt-5.6-luna` |
| `EMAIL_SEND_ENABLED` | `1`이면 실제 발송 | 미리보기만 |
| `SMTP_USER`, `SMTP_PASSWORD` | Gmail 주소와 앱 비밀번호 | 미리보기만 |
| `DB_PATH` | SQLite 위치 | `data/app.db` |
| `APP_VERSION` | `/health`에 보일 배포 커밋 | `dev` |

키는 코드·테스트·이미지·커밋에 넣지 않습니다. 로컬에서는 `.env`(git 제외)나 셸 환경변수로, 배포에서는 GitHub Secrets로만 넘깁니다.

## 테스트

```bash
.venv/Scripts/python -m pytest -q
```

테스트는 네트워크를 쓰지 않습니다. LLM 호출 함수와 메일 전송 함수를 주입받는 구조라서 테스트에서는 가짜 함수를 넣습니다. 키가 없어도, Wi-Fi를 꺼도 통과합니다.

## 테스트로 고정한 규칙

| # | 규칙 (X이면 Y) | 이유 코드 | 테스트 |
|---|---|---|---|
| 1 | 근거 문장이 원문 대화에 그대로 없으면 버린다. 여러 메시지를 이어 붙인 근거는 줄마다 원문에 있어야 하고, 4자 미만은 근거로 보지 않는다 | `no_evidence` | `test_validate.py`, `test_review_validate.py` |
| 2 | 담당자가 팀원 명단(별명 포함)에 없으면 버린다 | `unknown_assignee` | `test_validate.py` |
| 3 | "내일까지"·"금요일 오전까지"는 그 말을 한 메시지 날짜 기준으로 계산하고(시간대는 무시, 연말의 "1/5"는 다음 해), 마감이 그보다 앞이면 버린다 | `bad_due` | `test_dates.py`, `test_review_dates.py` |
| 4 | 없는 업무를 가리키는 선행 연결은 지우고, 순환을 만드는 연결은 거부한다 | `unknown_dep`, `cycle` | `test_roadmap.py` |
| 5 | 후행 업무의 마감이 선행 업무의 마감보다 빠르면 경고한다 | `schedule_conflict` | `test_roadmap.py` |
| 6 | 같은 담당자의 사실상 같은 제목은 합치고 나중 메시지의 기한을 따른다 | — | `test_roadmap.py` |
| 7 | 메일 수신자는 명단에 등록된 주소만 허용한다 | `not_in_roster` | `test_outbox.py` |
| 8 | 같은 대화·같은 수신자에게 두 번 보내지 않는다 | `already_sent` | `test_outbox.py`, `test_web.py` |
| 9 | 발송 설정이 없으면 보내지 않고 미리보기로 둔다 | `send_disabled` | `test_outbox.py`, `test_web.py` |
| 10 | 다른 사이트에서 온 POST와 모르는 Host는 거부하고, 이메일 칸에는 주소 하나만 받는다 | 403 / 400 | `test_review_web.py` |

## LLM을 믿지 않는 방법

| LLM이… | 제품 동작 | 테스트 |
|---|---|---|
| 대화에 없는 문장을 근거로 낸다 | 그 항목을 버리고 개수를 기록 | `test_validate.py` |
| 명단에 없는 사람을 담당자로 쓴다 | 버림 | `test_validate.py` |
| 날짜를 잘못 계산한다 | LLM은 기한 표현만 적고, 날짜는 코드가 계산 | `test_dates.py` |
| JSON이 아닌 글로 답한다 | 한 번만 다시 요청 | `test_llm.py` |
| 두 번 실패·시간 초과·키 없음 | 규칙 기반 추출(`@이름 ~ 부탁해`, `~ 할게`) | `test_llm.py`, `test_service.py` |

### 실제 ChatKHU로 돌려 보고 배운 것

가짜 응답 테스트는 모두 통과했지만, 실제 모델은 다음처럼 답했다. 두 경우 모두 테스트를 먼저 쓰고 규칙을 고쳤다.

- 근거를 **여러 메시지에서 줄바꿈으로 이어 붙여** 냈다. 그래서 `no_evidence`로 버려졌다. → 줄마다 원문에 있으면 인정한다.
- 기한을 "금요일 **오전**까지"처럼 시간대를 붙여 냈다. 그래서 기한 없음이 됐다. → 시간대 표현을 떼고 계산한다.
- 같은 대화도 실행마다 결과가 달랐다(8건 중 1건 버림, 5건 모두 통과).

리뷰에서 나온 지적과 반영 내역은 [docs/REVIEW.md](docs/REVIEW.md)에 있다.

LLM 호출·실패·대체·버린 항목 수는 화면 아래와 `/health`의 `stats`에 누적됩니다. 팀원 이메일 주소는 LLM에 보내지 않습니다.

## 구조

```
teamtodo/
  chatlog.py   카카오톡 PC 내보내기 파싱            ┐
  dates.py     상대 기한 계산                       │ 순수 로직
  validate.py  근거·담당자·기한·형식 검증            │ (DB·네트워크 없음)
  roadmap.py   선행 관계·순환·일정 충돌·중복 합치기   │
  outbox.py    수신자 제한·중복 발송 방지·사람별 요약 ┘
  llm.py       ChatKHU 호출(주입식), 1회 재시도, 규칙 기반 대체
  mailer.py    Gmail SMTP 발송(주입식)
  service.py   파싱 → 추출 → 검증 → 합치기 → 선행 관계
  store.py     SQLite(명단·발송 기록·통계), Docker volume에 저장
  web.py       FastAPI 화면과 /health
```

## 배포 (CI/CD)

`.github/workflows/ci-cd.yml`: **push → test → build → deploy**

- **test**: Secret 없이 `pytest`. 실패하면 build·deploy는 실행되지 않습니다.
- **build**: 이미지를 빌드해 키 없이 띄우고 `/health`를 확인한 뒤 Docker Hub에 push합니다.
- **deploy**: self-hosted Windows runner에서 기존 컨테이너를 백업 이름으로 바꾸고 새 이미지를 띄웁니다. `/health`가 `status=ok`이고 `version`이 새 커밋이 될 때까지 기다리고, 끝내 안 되면 이전 컨테이너로 되돌립니다. 데이터는 named volume `hw6-team-todo-data`에 있어 재배포 뒤에도 남습니다.

PR에서는 test만 돌고, build·deploy는 main에 병합된 뒤에만 실행됩니다.
