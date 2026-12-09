<<<<<<< HEAD
# 해야할 것들

  ## AI 부분
  1. 채팅방 txt 파일을 받아서 적절한 결과물을 내놓는 LLM 만들기
     - LLM은 가급적 로컬 환경에서 돌아갈수 있게
     - 적절한 정책(개인적인 내용, 정치적 내용 등 포함하지 않도록)
     - AGENT화, LANGRAGH 등 활용 권장

  ## 풀스택 부분

  2. 예쁘게 꾸미는거는 나중에, 우선 버튼이나 박스 위치 등 프론트엔드 구조 확정

  3. 로그인 화면 구현 필요

  4. 우선 LOCALHOST로 동작하도록 진행. AI 시험이 충분히 완성되면 서버 띄우기

  5. 현재 북마크로 동작하는 MM 채팅방 내역 가져오는 과정을 단순화하기 필요
  





# MM 채팅방 분석 — 웹 서비스 뼈대

Mattermost 채팅방 대화 파일을 올리면, 가릴 것을 먼저 확인한 뒤 방과 사람별 리포트를 보여 주는 웹 서비스입니다.
프론트엔드, 백엔드, DB가 한 번에 도는 가장 작은 형태로 만들었습니다.

```
파일 올리기  →  분석 전 확인 (무엇을 가렸는지)  →  결과 (글 + 통계 대시보드)
```

## 실행

Python 3.11 이상이 필요합니다.

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

브라우저에서 http://localhost:8000 을 열고 **샘플 대화로 해 보기**를 누르면 됩니다.
설정 파일이 없어도 돌아갑니다. DB는 `data/app.db`(SQLite)에 자동으로 생기고, 분석 글은 규칙으로 만듭니다.

API 문서 화면은 http://localhost:8000/docs 입니다.

### 로컬 LLM (Ollama)

Windows UCRT64/Git Bash 기준. Python 3.11 이상과 [Ollama](https://ollama.com/download)가 필요합니다. 프로젝트 폴더에서 최초 한 번 실행합니다.

```bash
python -m venv .venv
.venv/Scripts/python.exe -X utf8 -m pip install -r requirements.txt
ollama pull qwen3:4b
```

Windows에서 SQLAlchemy DLL이 차단되면 설치 명령 앞에 `DISABLE_SQLALCHEMY_CEXT=1`을 붙이고, `pip install`에 `--no-cache-dir --no-binary=sqlalchemy`를 추가합니다.

별도 터미널에서 Ollama를 실행합니다. 스크립트는 Intel GPU만 확인되면 Vulkan을 사용하고, 그 외에는 Ollama 기본 설정을 사용합니다. 실행 중인 Ollama에 다른 GPU 설정을 적용하려면 먼저 Ollama 앱을 종료하세요.

```bash
powershell.exe -NoProfile -File ./start-ollama.ps1
```

`-Gpu Default`로 기본 설정, `-Gpu Vulkan`으로 Vulkan을 선택할 수 있습니다. `-Check`는 시작 없이 선택된 설정과 로드된 모델 상태를 표시합니다.

다른 터미널에서 분석 서버를 실행한 뒤 [localhost:8000](http://localhost:8000)에서 파일을 올립니다. Ollama 서버가 실행 중이어야 합니다.

```bash
ANALYSIS_MODE=gms GMS_BASE_URL=http://127.0.0.1:11434/v1 \
GMS_API_KEY=ollama GMS_CHAT_MODEL=qwen3:4b GMS_TIMEOUT_SECONDS=300 \
.venv/Scripts/python.exe -X utf8 -m uvicorn app.main:app
```

결과 하단의 `AI(qwen3:4b)`로 생성 여부를, 모델 실행 중 `ollama ps`로 GPU 사용 여부를 확인합니다.


## 폴더 구조

```
app/
  main.py              서버 시작점, 보안 헤더, 정적 파일
  config.py            설정 (.env)
  db.py  models.py     DB 연결, 테이블 2개 (analyses, narratives)
  routers/analyses.py  API
  services/
    parsing.py         올린 파일(txt, JSON) → 메시지 목록
    stats.py           통계 (코드로 계산)
    masking.py         가명·가림·제외 규칙
    payload.py         LLM에 보낼 요약본, 되돌림 표, 확인 화면 미리보기
    narrative.py       분석 글: GMS 호출, 받은 뒤 검사, 규칙 기반 글
frontend/              화면 (빌드 도구 없는 HTML, CSS, JS)
  tools/               대화 파일을 만드는 북마크 도구 안내 페이지
sample/                가짜 대화 (make_sample.py 로 다시 만들 수 있음)
tests/                 pytest
```

## 올릴 수 있는 파일

| 형식 | 만드는 곳 |
|---|---|
| `.txt` | 팀에서 쓰던 형식 (`─── 날짜 ───`, `[시:분] 이름[반]: 내용`) |
| `.json` | 북마크 도구가 만든 파일 (`mm-channel-export/1`) |

## API

| 메서드 | 주소 | 하는 일 |
|---|---|---|
| POST | `/api/analyses` | 파일 올리기 (`file`, `extra_mask_words`). 통계와 가림 결과를 만들고 `pending` 상태로 저장 |
| GET | `/api/analyses` | 끝난 분석 목록 |
| GET | `/api/analyses/{id}` | 통계, 가림 건수, 미리보기 |
| POST | `/api/analyses/{id}/narratives` | 분석 글 만들기 (`{"tone": "mild" 또는 "spicy", "regenerate": false}`) |
| GET | `/api/analyses/{id}/narratives/{tone}` | 만들어 둔 글 |
| DELETE | `/api/analyses/{id}` | 분석과 글 지우기 |
| GET | `/api/health` | 상태 (DB 종류, 분석 글 방식) |

## 데이터를 다루는 방식

- **올린 파일은 저장하지 않습니다.** 메모리에서 읽고 통계를 낸 뒤 버립니다.
- **DB에 남는 것**: 참여자 이름, 통계, 사람별 말버릇 낱말, 대표 메시지 수십 개(가명 처리본과 원문).
  샘플 기준으로 원문 11만 자 중 1만 6천 자 정도가 남습니다.
- **어디에도 남기지 않는 메시지**: 파일만 있는 메시지, 민감한 낱말(`masking.py`의 `SENSITIVE_WORDS`)이 든 메시지,
  토큰처럼 보이는 긴 문자열이나 전화번호·이메일이 든 메시지.
- **LLM에 보내는 것**: 이름은 P1, P2…로, 링크·멘션·이모지 코드·직접 추가한 낱말은 꼬리표로 바꾼 요약본만 보냅니다.
  화면에 보여 줄 때 서버에서 이름을 되돌립니다.
- **받은 뒤 검사**: 인용문이 보낸 내용에 실제로 있는지, 없는 사람 ID를 쓰지 않았는지 확인합니다.
  통과하지 못하면 한 번 다시 시키고, 그래도 안 되면 규칙 기반 글로 바꿉니다.
- 확인 화면에서 멈춘 기록은 24시간 뒤 다음 업로드 때 지워집니다.

## 설정

`.env.example` 을 `.env` 로 복사해서 씁니다.

| 이름 | 기본값 | 뜻 |
|---|---|---|
| `DATABASE_URL` | `data/app.db` (SQLite) | DB 주소 |
| `ANALYSIS_MODE` | `auto` | `auto`: 키가 있으면 GMS / `gms` / `local`: 규칙 기반만 |
| `GMS_API_KEY` | 없음 | GMS 키. 없으면 서버 밖으로 나가는 내용이 없습니다 |
| `GMS_CHAT_MODEL` | `gpt-5-nano` | 모델 이름 |
| `ON_UNKNOWN_NUMBERS` | `warn` | LLM이 입력에 없는 숫자를 썼을 때 `warn`(경고 표시) 또는 `fallback`(규칙 기반으로 교체) |
| `MAX_PEOPLE_IN_NARRATIVE` | `12` | LLM에 보내는 사람 수 상한 |
| `MAX_UPLOAD_MB` | `20` | 파일 크기 상한 |
| `MIN_MESSAGES` | `30` | 이보다 메시지가 적으면 분석하지 않음 |

### PostgreSQL 로 바꾸기

```bash
pip install psycopg2-binary
# .env
DATABASE_URL=postgresql+psycopg2://사용자:비밀번호@localhost:5432/DB이름
```

테이블은 서버를 켤 때 자동으로 만들어집니다. 테이블 구조를 바꾸기 시작하면 Alembic 같은 마이그레이션 도구가 필요합니다.

## 테스트

```bash
python -m pytest -q
# PostgreSQL 에서 돌리기 (테이블을 지우고 다시 만드니 테스트 전용 DB를 쓰세요)
TEST_DATABASE_URL=postgresql+psycopg2://사용자:비밀번호@localhost:5432/테스트DB python -m pytest -q
```

## 확인한 것과 못 한 것

확인한 것 (Linux, Python 3.11과 3.13):

- pytest 31개: SQLite와 PostgreSQL 16 양쪽에서 통과
- 브라우저로 전체 흐름 33개 항목: 올리기, 확인, 낱말 추가, 두 말투, 목록, JSON 파일, 잘못된 파일, 지우기, 390px 화면, 어두운 화면
- GMS 경로는 OpenAI 형식으로 답하는 모의 서버로 확인 (정상 답, 깨진 JSON, 지어낸 인용문, 없는 숫자, 연결 실패)

못 한 것:

- **실제 GMS 호출.** 키를 넣고 한 번 돌려 봐야 합니다. 모델에 따라 답이 느리거나 형식이 다를 수 있습니다.
- **Windows 에서의 실행.**
- **실제 SSAFY Mattermost 에서 만든 파일.** 형식은 맞췄지만 실물로는 못 봤습니다.

## 아직 없는 것

- **로그인이 없습니다.** 주소를 아는 사람은 누구나 분석 목록과 결과를 볼 수 있습니다.
  로그인을 붙이기 전에는 내 컴퓨터(localhost)에서만 켜고, 다른 사람이 접속할 수 있는 서버에는 올리지 마세요.
- 분석 글 만들기는 요청 안에서 끝날 때까지 기다립니다. GMS 가 느리면 화면도 그만큼 기다립니다 (작업 큐 없음).
- 사람이 12명을 넘으면 메시지가 많은 12명만 글에 나옵니다. 나머지는 통계 표에만 있습니다.
- 본인 성향 분석, 대화 검색 에이전트는 들어 있지 않습니다.

`data/` 에는 참여자 이름과 대표 메시지가 들어 있습니다. `.gitignore` 에 넣어 두었습니다.
프로젝트 폴더가 OneDrive 처럼 동기화되는 곳이면 `DATABASE_URL` 로 DB 위치를 다른 곳으로 옮기세요.

실제 채팅방 대화를 쓰기 전에 방 사람들의 동의와, 대화를 GMS 로 보내도 되는지 확인이 필요합니다.
=======
# mm-service
mm chat
>>>>>>> c7a288d32a16f01ae9f46c877f004e6e38146f62
