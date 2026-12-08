"""테스트 설정.

기본은 임시 SQLite 파일에서 돈다. 다른 DB 에서 돌리려면 TEST_DATABASE_URL 을 준다.
    TEST_DATABASE_URL=postgresql+psycopg2://사용자:비밀번호@localhost:5432/테스트DB python -m pytest -q
분석 글은 규칙 기반(local)으로 고정한다. GMS 경로는 test_narrative.py 가 모의 서버로 따로 시험한다.
"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

os.environ["APP_LOAD_ENV_FILE"] = "0"
os.environ["ANALYSIS_MODE"] = "local"
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{tempfile.mkdtemp()}/test.db"
for key in ("GMS_API_KEY", "MAX_UPLOAD_MB", "MIN_MESSAGES", "MAX_PEOPLE_IN_NARRATIVE", "ON_UNKNOWN_NUMBERS"):
    os.environ.pop(key, None)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402

SAMPLE = ROOT / "sample" / "sample_chat.txt"


@pytest.fixture()
def client():
    Base.metadata.drop_all(engine)
    with TestClient(app) as test_client:      # 시작할 때 테이블을 만든다
        yield test_client


@pytest.fixture(scope="session")
def sample_bytes():
    return SAMPLE.read_bytes()


def make_chat(people, per_person=20):
    """이름 목록으로 작은 txt 대화를 만든다."""
    lines = ["", "─── 2026-11-02 ───"]
    minute = 0
    for round_no in range(per_person):
        for name in people:
            minute += 1
            lines.append(f"[{9 + minute // 60:02d}:{minute % 60:02d}] {name}[테스트_1반]: {name}의 {round_no}번째 말이에요 오늘 점심 뭐 먹지")
    return ("\n".join(lines) + "\n").encode("utf-8")
