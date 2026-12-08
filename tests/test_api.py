"""API 전체 흐름과 오류 응답, 저장 내용 확인."""
import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app import config
from app.db import SessionLocal
from app.models import Analysis, Narrative

from conftest import make_chat


def upload(client, raw, name="샘플 수다방.txt", words=""):
    return client.post("/api/analyses", files={"file": (name, raw, "text/plain")}, data={"extra_mask_words": words})


def test_full_flow(client, sample_bytes):
    assert client.get("/api/health").json()["narrative_mode"] == "local"
    created = upload(client, sample_bytes)
    assert created.status_code == 201
    a = created.json()
    assert a["status"] == "pending" and a["label"] == "샘플 수다방" and a["messages"] == 2991 and a["people"] == 6
    assert a["narratives"] == [] and a["small_room"] is False
    assert client.get("/api/analyses").json() == []                        # 확인 전에는 목록에 없다

    first = client.post(f"/api/analyses/{a['id']}/narratives", json={"tone": "mild"})
    assert first.status_code == 201 and first.json()["source"] == "local"
    again = client.post(f"/api/analyses/{a['id']}/narratives", json={"tone": "mild"})
    assert again.status_code == 200 and again.json()["content"] == first.json()["content"]      # 있는 글은 다시 만들지 않는다
    assert client.post(f"/api/analyses/{a['id']}/narratives", json={"tone": "mild", "regenerate": True}).status_code == 201
    assert client.post(f"/api/analyses/{a['id']}/narratives", json={"tone": "spicy"}).status_code == 201

    detail = client.get(f"/api/analyses/{a['id']}").json()
    assert detail["status"] == "ready" and detail["narratives"] == ["mild", "spicy"]
    assert [x["id"] for x in client.get("/api/analyses").json()] == [a["id"]]
    spicy = client.get(f"/api/analyses/{a['id']}/narratives/spicy").json()
    people = spicy["content"]["people"]
    assert people[0]["name"] == "김도윤"
    shown_text = json.dumps([{k: v for k, v in p.items() if k != "id"} for p in people] + [spicy["content"]["room"], spicy["content"]["scenes"]], ensure_ascii=False)
    assert not any(f"P{n}" in shown_text for n in range(1, 7))            # 화면에 보이는 글에는 가명이 남지 않는다

    assert client.delete(f"/api/analyses/{a['id']}").status_code == 204
    assert client.get(f"/api/analyses/{a['id']}").status_code == 404
    with SessionLocal() as db:
        assert db.scalars(select(Narrative)).all() == []                   # 분석을 지우면 글도 지워진다


def test_what_is_stored(client, sample_bytes):
    """대화 전체는 저장하지 않는다. 보내지 않기로 한 메시지는 어디에도 남지 않는다."""
    a = upload(client, sample_bytes).json()
    client.post(f"/api/analyses/{a['id']}/narratives", json={"tone": "mild"})
    with SessionLocal() as db:
        row = db.get(Analysis, a["id"])
        stored = json.dumps([row.stats, row.payload, row.unmask, row.mask_report, row.preview,
                             [n.content for n in row.narratives]], ensure_ascii=False)
        payload = json.dumps(row.payload, ensure_ascii=False)
    assert len(stored) < len(sample_bytes) / 5                               # 원문(약 20만 자)보다 훨씬 작다
    for secret in ("sk-test-abcdEFGH1234ijklMNOP5678", "010-0000-0000", "와이파이 비밀번호"):
        assert secret not in stored
    for name in ("김도윤", "정하린", "도윤", "하린", "example.com"):       # LLM 에 보내는 내용에는 실명·링크가 없다
        assert name not in payload
    assert a["mask_report"]["excluded"] == {"sensitive_word": 1, "secret": 1, "contact": 1}
    assert any(line["excluded"] for line in a["preview"]["lines"])


def test_extra_mask_words(client, sample_bytes):
    a = upload(client, sample_bytes, words="제육왕, 제육").json()
    assert a["mask_report"]["extra_words"] == ["제육왕", "제육"] and a["mask_report"]["replaced"]["custom"] > 50
    with SessionLocal() as db:
        assert "제육" not in json.dumps(db.get(Analysis, a["id"]).payload, ensure_ascii=False)
    shown = client.post(f"/api/analyses/{a['id']}/narratives", json={"tone": "mild"}).json()
    assert "[가림]" not in json.dumps(shown["content"]["people"], ensure_ascii=False)     # 결과 화면에서는 원문으로 되돌린다


def test_upload_errors(client, sample_bytes, monkeypatch):
    assert "메시지를 찾지 못했어요" in upload(client, "메모입니다".encode("utf-8")).json()["detail"]
    few = upload(client, make_chat(["정하린", "김도윤"], per_person=5))
    assert few.status_code == 400 and "30개 이상" in few.json()["detail"]
    alone = upload(client, make_chat(["정하린"], per_person=40))
    assert alone.status_code == 400 and "한 명뿐" in alone.json()["detail"]
    monkeypatch.setattr(config, "MAX_UPLOAD_MB", 0)
    assert upload(client, sample_bytes).status_code == 413
    assert client.get("/api/analyses/없는아이디").status_code == 404
    assert client.delete("/api/analyses/없는아이디").status_code == 404
    monkeypatch.setattr(config, "MAX_UPLOAD_MB", 20)
    a = upload(client, sample_bytes).json()
    assert client.post(f"/api/analyses/{a['id']}/narratives", json={"tone": "sweet"}).status_code == 422
    assert client.get(f"/api/analyses/{a['id']}/narratives/mild").status_code == 404


def test_small_room_and_many_people(client):
    small = upload(client, make_chat(["정하린", "김도윤"])).json()
    assert small["small_room"] is True
    names = [f"사람{chr(0xAC00 + i * 28)}" for i in range(15)]
    big = upload(client, make_chat(names, per_person=6)).json()
    assert big["people"] == 15 and len(big["stats"]["people"]) == 15
    with SessionLocal() as db:
        payload = db.get(Analysis, big["id"]).payload
    assert len(payload["people"]) == 12 and payload["people_omitted"] == 3      # LLM 에는 12명까지만 보낸다
    shown = client.post(f"/api/analyses/{big['id']}/narratives", json={"tone": "spicy"}).json()
    assert len(shown["content"]["people"]) == 12


def test_stale_pending_records_are_purged(client, sample_bytes):
    old = upload(client, sample_bytes).json()
    kept = upload(client, sample_bytes).json()
    client.post(f"/api/analyses/{kept['id']}/narratives", json={"tone": "mild"})
    with SessionLocal() as db:
        long_ago = datetime.now(timezone.utc) - timedelta(hours=config.PENDING_TTL_HOURS + 1)
        for row in db.scalars(select(Analysis)):
            row.created_at = long_ago
        db.commit()
    upload(client, sample_bytes)
    assert client.get(f"/api/analyses/{old['id']}").status_code == 404        # 확인 단계에서 멈춘 오래된 기록은 지운다
    assert client.get(f"/api/analyses/{kept['id']}").status_code == 200       # 끝난 분석은 그대로 둔다


def test_pages_and_headers(client):
    page = client.get("/")
    assert page.status_code == 200 and "script-src 'self'" in page.headers["content-security-policy"]
    assert client.get("/app.js").status_code == 200 and client.get("/sample/sample_chat.txt").status_code == 200
    assert client.get("/api/health").headers["cache-control"] == "no-store"
    tools = client.get("/tools/MM_채널_내보내기_설치.html")
    assert tools.status_code == 200 and "content-security-policy" not in tools.headers
