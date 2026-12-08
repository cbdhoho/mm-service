"""설정. 프로젝트 폴더의 .env 를 읽는다 (이미 설정된 환경 변수가 우선).

값은 쓸 때마다 config.이름 으로 읽는다. 테스트에서 바꿔 끼울 수 있게 하기 위해서다.
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_env_file(path: Path) -> None:
    """KEY=VALUE 형식의 .env 를 읽는다. 외부 라이브러리 없이 동작한다."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
            value = value[1:-1]
        if key:
            os.environ.setdefault(key, value)


if os.getenv("APP_LOAD_ENV_FILE", "1") != "0":
    _load_env_file(ROOT / ".env")

# ── 저장소 ──
# 기본은 설치가 필요 없는 SQLite 파일. PostgreSQL 은 주소만 바꾸면 된다.
#   DATABASE_URL=postgresql+psycopg2://사용자:비밀번호@localhost:5432/DB이름
DATABASE_URL = os.getenv("DATABASE_URL") or f"sqlite:///{(ROOT / 'data' / 'app.db').as_posix()}"

# ── 올리는 파일 ──
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB") or 20)
MIN_MESSAGES = int(os.getenv("MIN_MESSAGES") or 30)          # 이보다 적으면 분석하지 않는다
PENDING_TTL_HOURS = int(os.getenv("PENDING_TTL_HOURS") or 24)  # '확인' 단계에서 멈춘 기록을 지우는 시간
APP_TIMEZONE = os.getenv("APP_TIMEZONE") or "Asia/Seoul"      # JSON 파일의 시각을 이 시간대로 읽는다

# ── 분석 글(LLM) ──
# auto: GMS_API_KEY 가 있으면 GMS, 없으면 규칙 기반 / gms: 항상 GMS / local: 항상 규칙 기반
ANALYSIS_MODE = (os.getenv("ANALYSIS_MODE") or "auto").lower()
GMS_API_KEY = os.getenv("GMS_API_KEY") or ""
GMS_BASE_URL = (os.getenv("GMS_BASE_URL") or "https://gms.ssafy.io/gmsapi/api.openai.com/v1").rstrip("/")
GMS_CHAT_MODEL = os.getenv("GMS_CHAT_MODEL") or "gpt-5-nano"
GMS_TIMEOUT_SECONDS = int(os.getenv("GMS_TIMEOUT_SECONDS") or 120)
# LLM 이 입력에 없는 숫자를 썼을 때: warn = 결과에 경고를 붙여 보여 준다 / fallback = 규칙 기반 결과로 바꾼다
ON_UNKNOWN_NUMBERS = (os.getenv("ON_UNKNOWN_NUMBERS") or "warn").lower()
# LLM 에 보내는 사람 수 상한 (메시지가 많은 순). 나머지는 통계 표에만 나온다.
MAX_PEOPLE_IN_NARRATIVE = int(os.getenv("MAX_PEOPLE_IN_NARRATIVE") or 12)

FRONTEND_DIR = ROOT / "frontend"
SAMPLE_DIR = ROOT / "sample"


def narrative_mode() -> str:
    """지금 설정에서 분석 글을 무엇으로 만드는지: 'gms' 또는 'local'."""
    if ANALYSIS_MODE == "local":
        return "local"
    if ANALYSIS_MODE == "gms":
        return "gms"
    return "gms" if GMS_API_KEY else "local"
