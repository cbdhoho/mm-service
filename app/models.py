"""테이블 정의.

analyses    올린 대화 하나의 분석 기록. 대화 원문은 저장하지 않는다.
            저장하는 것: 통계(stats), LLM 에 보낼 가림 처리본(payload), 가명을 이름으로 되돌리는 표(unmask),
                         가림 처리 건수(mask_report), 확인 화면용 미리보기(preview)
narratives  분석 글. 분석 하나에 말투(순한맛·매운맛)별로 하나씩.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _new_id() -> str:
    return uuid.uuid4().hex


class Analysis(Base):
    __tablename__ = "analyses"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_new_id)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, index=True)
    label: Mapped[str] = mapped_column(String(200))
    source_format: Mapped[str] = mapped_column(String(10))            # txt | json
    status: Mapped[str] = mapped_column(String(10), default="pending", index=True)   # pending(확인 전) | ready
    message_count: Mapped[int] = mapped_column(Integer)
    people_count: Mapped[int] = mapped_column(Integer)
    first_day: Mapped[str] = mapped_column(String(10))
    last_day: Mapped[str] = mapped_column(String(10))
    stats: Mapped[dict] = mapped_column(JSON)
    payload: Mapped[dict] = mapped_column(JSON)
    unmask: Mapped[dict] = mapped_column(JSON)
    mask_report: Mapped[dict] = mapped_column(JSON)
    preview: Mapped[dict] = mapped_column(JSON)

    narratives: Mapped[list["Narrative"]] = relationship(back_populates="analysis", cascade="all, delete-orphan")


class Narrative(Base):
    __tablename__ = "narratives"
    __table_args__ = (UniqueConstraint("analysis_id", "tone", name="uq_narrative_tone"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    analysis_id: Mapped[str] = mapped_column(ForeignKey("analyses.id", ondelete="CASCADE"), index=True)
    tone: Mapped[str] = mapped_column(String(10))                     # mild | spicy
    source: Mapped[str] = mapped_column(String(10))                   # gms | local
    model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    content: Mapped[dict] = mapped_column(JSON)                       # 가명(P1…) 상태 그대로 저장한다
    checks: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    analysis: Mapped[Analysis] = relationship(back_populates="narratives")
