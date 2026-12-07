# 계획 (Step 0, 코드 작성 전)

작성: 2026-12-07 · 마감: 2026-12-09 23:59

## 서비스
팀플 단톡방 대화나 회의록을 붙여 넣으면 할 일 카드(담당·시작·마감·선행 업무·목적·할 일)를 뽑아 사람별 로드맵으로 보여 주고, 각 팀원에게 자기 할 일을 메일로 보낸다.

팀원 시나리오: 나(Gmail), 나(KHU 계정), 메일 주소 없는 가상 팀원 1명.

## 할 일 카드 형식
```json
{"id": "T1", "who": "승민", "title": "데이터 검사", "start": "2026-12-08", "due": "2026-12-10",
 "deps": [], "why": "...", "steps": ["..."], "evidence": "대화에서 그대로 복사한 문장"}
```

## 테스트로 고정할 규칙
| # | 규칙 (X이면 Y) | 이유 코드 | 모듈 |
|---|---|---|---|
| 1 | 근거 문장이 원문 대화에 그대로 없으면 버린다 | `no_evidence` | validate |
| 2 | 담당자가 팀원 명단(별명 포함)에 없으면 버린다 | `unknown_assignee` | validate |
| 3 | "내일까지"·"금요일까지"는 그 말을 한 메시지 날짜 기준으로 계산하고, 마감이 메시지 날짜보다 앞이면 버린다 | `bad_due` | dates, validate |
| 4 | 없는 업무를 가리키는 선행 연결은 지우고, 순환을 만드는 연결은 거부한다 | `cycle` | roadmap |
| 5 | 후행 업무가 선행 업무 마감보다 먼저 시작하면 경고한다 | `schedule_conflict` | roadmap |
| 6 | 같은 담당자의 사실상 같은 제목은 하나로 합친다 | — | validate |
| 7 | 메일 수신자는 명단에 등록된 주소만 허용한다 | — | outbox |
| 8 | 같은 대화·같은 수신자에게 두 번 보내지 않는다 | — | outbox |
| 9 | 발송 설정이 없으면 보내지 않고 미리보기로 저장한다 | — | outbox |

## 모듈
- 순수 로직(DB·네트워크 없음): `chatlog`(카톡 PC 내보내기 파싱), `dates`, `validate`, `roadmap`, `digest`(사람별 메일 본문), `outbox`
- 외부 연결(주입식): `llm`(ChatKHU, OpenAI 호환), `mailer`(Gmail SMTP)
- 서비스: FastAPI `web`, `/health`, Docker volume의 SQLite

## LLM 사용과 대체 동작
| LLM이… | 제품 동작 | 고정하는 테스트 |
|---|---|---|
| 근거 없는 할 일을 낸다 | 버림 | test_validate |
| 명단에 없는 담당자를 쓴다 | 버림 | test_validate |
| JSON이 아닌 글로 답한다 | 한 번 재시도 | test_llm |
| 두 번 실패·시간 초과·키 없음 | 규칙 기반 추출("@이름 ~까지", "이름: ~하기") | test_llm |

호출·실패·버림·대체 횟수를 세어 화면과 `/health`에 보인다.

## 배포
HW3 파이프라인(GitHub Actions → Docker Hub → self-hosted Windows runner)을 재사용하고 맨 앞에 test 작업을 둔다. build·deploy는 `needs: test`. 배포 뒤 `/health`의 커밋이 새 커밋인지 확인하고, 아니면 이전 이미지로 되돌린다.

## 범위 밖
- 실제 카카오톡 연동·자동 수집
- IKEA 로드맵 같은 연결선 그리기(담당자별 줄 + 선행 업무 표시로 단순화)
- Gmail API OAuth(앱 비밀번호 SMTP로 대신함)
