"""웹 서버 시작점.

    uvicorn app.main:app --reload        → http://localhost:8000

/api/…     REST API (app/routers)
/sample/…  샘플 대화 파일
/          화면 (frontend/ 의 정적 파일)
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from . import config
from .db import engine, init_db
from .routers import analyses


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="MM 채팅방 분석", version="0.1.0", lifespan=lifespan)
app.include_router(analyses.router)


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    # 화면은 자기 파일만 불러오고, 다른 사이트로는 아무것도 보내지 않는다.
    # (예외: API 문서 화면과, 북마크 설치 안내 페이지는 자기 안에 스크립트를 담고 있다)
    if not request.url.path.startswith(("/docs", "/openapi.json", "/redoc", "/tools/")):
        response.headers.setdefault("Content-Security-Policy",
                                    "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
                                    "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


@app.get("/api/health")
def health():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status": "ok", "database": engine.dialect.name, "narrative_mode": config.narrative_mode(),
            "max_upload_mb": config.MAX_UPLOAD_MB}


if config.SAMPLE_DIR.is_dir():
    app.mount("/sample", StaticFiles(directory=config.SAMPLE_DIR), name="sample")
app.mount("/", StaticFiles(directory=config.FRONTEND_DIR, html=True), name="frontend")
