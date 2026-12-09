"""분석 API.

POST   /api/analyses                     파일 올리기 → 통계·가림 처리 → '확인 전(pending)' 기록 생성
GET    /api/analyses                     끝난 분석 목록
GET    /api/analyses/{id}                분석 하나 (통계, 가림 건수, 미리보기, 만들어진 말투 목록)
POST   /api/analyses/{id}/narratives     분석 글 만들기 {tone: mild|spicy}  ← 외부 모델(GMS)로 나가는 유일한 지점
GET    /api/analyses/{id}/narratives/{tone}
DELETE /api/analyses/{id}                지우기

올린 파일의 원문은 요청을 처리하는 동안 메모리에만 있고, 디스크와 DB 에 저장하지 않는다.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import config
from ..db import get_db
from ..models import Analysis, Narrative
from ..services import narrative as narrative_service
from ..services.masking import Masker, clean_extra_words, excluded_reason
from ..services.parsing import ChatFileError, load_messages
from ..services.payload import build_mask_report, build_payload, build_preview, build_unmask
from ..services.stats import compute_stats

router = APIRouter(prefix="/api/analyses", tags=["analyses"])
SMALL_ROOM = 3      # 이 인원 이하면 가명을 써도 누구인지 알 수 있다고 알려 준다


class NarrativeRequest(BaseModel):
    tone: str = "mild"
    regenerate: bool = False


def _summary(a: Analysis) -> dict:
    return {"id": a.id, "label": a.label, "status": a.status, "created_at": a.created_at.isoformat(),
            "source_format": a.source_format, "messages": a.message_count, "people": a.people_count,
            "first_day": a.first_day, "last_day": a.last_day}


def _detail(a: Analysis) -> dict:
    return {**_summary(a), "stats": a.stats, "mask_report": a.mask_report, "preview": a.preview,
            "small_room": a.people_count <= SMALL_ROOM,
            "narratives": sorted(n.tone for n in a.narratives),
            "narrative_mode": config.narrative_mode(),
            "narrative_model": config.GMS_CHAT_MODEL if config.narrative_mode() == "gms" else None}


def _narrative_out(n: Narrative, a: Analysis) -> dict:
    return {"tone": n.tone, "source": n.source, "model": n.model, "created_at": n.created_at.isoformat(),
            "checks": {"ai_scope": n.checks.get("ai_scope"),
                       "unknown_numbers": n.checks.get("unknown_numbers", []),
                       "quotes_checked": n.checks.get("quotes_checked", 0),
                       "fallback_reason": n.checks.get("fallback_reason", "")},
            "content": narrative_service.unmask(n.content, a.unmask)}


def _get(db: Session, analysis_id: str) -> Analysis:
    analysis = db.get(Analysis, analysis_id)
    if analysis is None:
        raise HTTPException(404, "분석 기록을 찾지 못했어요. 지워졌을 수 있어요.")
    return analysis


def _purge_stale(db: Session) -> None:
    """'확인' 단계에서 멈춘 오래된 기록을 지운다."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=config.PENDING_TTL_HOURS)
    for stale in db.scalars(select(Analysis).where(Analysis.status == "pending", Analysis.created_at < cutoff)):
        db.delete(stale)
    db.commit()


@router.post("", status_code=201)
def create_analysis(file: UploadFile = File(...), extra_mask_words: str = Form(""), db: Session = Depends(get_db)):
    limit = config.MAX_UPLOAD_MB * 1024 * 1024
    raw = file.file.read(limit + 1)
    if len(raw) > limit:
        raise HTTPException(413, f"파일이 너무 커요. {config.MAX_UPLOAD_MB}MB 이하만 올릴 수 있어요.")
    try:
        msgs, meta = load_messages(file.filename or "", raw)
    except ChatFileError as error:
        raise HTTPException(400, str(error)) from error
    del raw
    if len(msgs) < config.MIN_MESSAGES:
        raise HTTPException(400, f"메시지가 {len(msgs)}개뿐이에요. {config.MIN_MESSAGES}개 이상이어야 분석할 수 있어요.")

    stats = compute_stats(msgs)
    # 보내지 않기로 한 메시지(민감한 낱말·비밀값·연락처)는 저장되는 통계에서도 뺀다.
    stats["top_reacted"] = [t for t in stats["top_reacted"] if excluded_reason(msgs[t["id"]]) is None]
    names = [p["name"] for p in stats["people"]]
    if len(names) < 2:
        raise HTTPException(400, "말한 사람이 한 명뿐이에요. 두 명 이상의 대화를 올려 주세요.")
    extra_words = clean_extra_words(extra_mask_words)
    masker = Masker(names, extra_words)
    named = build_payload(msgs, stats, None, config.MAX_PEOPLE_IN_NARRATIVE)
    masked = build_payload(msgs, stats, masker, config.MAX_PEOPLE_IN_NARRATIVE)

    _purge_stale(db)
    analysis = Analysis(
        label=meta["label"], source_format=meta["format"], status="pending",
        message_count=stats["room"]["messages"], people_count=stats["room"]["people"],
        first_day=stats["room"]["first_day"], last_day=stats["room"]["last_day"],
        stats=stats, payload=masked, unmask=build_unmask(named, masked, masker),
        mask_report=build_mask_report(msgs, names, extra_words),
        preview={"lines": build_preview(msgs, names, extra_words)},
    )
    db.add(analysis)
    db.commit()
    return _detail(analysis)


@router.get("")
def list_analyses(db: Session = Depends(get_db)):
    rows = db.scalars(select(Analysis).where(Analysis.status == "ready").order_by(Analysis.created_at.desc()).limit(30))
    return [_summary(a) for a in rows]


@router.get("/{analysis_id}")
def get_analysis(analysis_id: str, db: Session = Depends(get_db)):
    return _detail(_get(db, analysis_id))


@router.post("/{analysis_id}/narratives")
def create_narrative(analysis_id: str, body: NarrativeRequest, response: Response, db: Session = Depends(get_db)):
    if body.tone not in narrative_service.TONES:
        raise HTTPException(422, "tone 은 mild 또는 spicy 여야 해요.")
    analysis = _get(db, analysis_id)
    existing = next((n for n in analysis.narratives if n.tone == body.tone), None)
    if existing and not body.regenerate:
        return _narrative_out(existing, analysis)
    content, meta = narrative_service.generate(analysis.payload, body.tone)
    if existing:
        existing.content, existing.source, existing.model, existing.checks = content, meta["source"], meta["model"], meta["checks"]
        existing.created_at = datetime.now(timezone.utc)
        row = existing
    else:
        row = Narrative(analysis_id=analysis.id, tone=body.tone, source=meta["source"], model=meta["model"],
                        content=content, checks=meta["checks"])
        analysis.narratives.append(row)
    analysis.status = "ready"
    db.commit()
    response.status_code = 201
    return _narrative_out(row, analysis)


@router.get("/{analysis_id}/narratives/{tone}")
def get_narrative(analysis_id: str, tone: str, db: Session = Depends(get_db)):
    analysis = _get(db, analysis_id)
    row = next((n for n in analysis.narratives if n.tone == tone), None)
    if row is None:
        raise HTTPException(404, "이 말투의 분석 글은 아직 만들지 않았어요.")
    return _narrative_out(row, analysis)


@router.delete("/{analysis_id}", status_code=204)
def delete_analysis(analysis_id: str, db: Session = Depends(get_db)):
    db.delete(_get(db, analysis_id))
    db.commit()
    return Response(status_code=204)
