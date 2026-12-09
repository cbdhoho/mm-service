"""LLM 에 보낼 입력(payload)과 확인 화면용 미리보기를 만든다.

대화 전체를 보내지 않는다. 통계와, 사람별 대표 메시지 8개, 리액션 상위 메시지, 장면 3개만 보낸다.
"""
from __future__ import annotations

import random
from collections import Counter, defaultdict

from .masking import Masker, excluded_reason
from .stats import informative

PERSON_KEYS = ("msgs", "share_pct", "avg_len", "kk_msg_pct", "longest_kk", "question_pct", "night_pct",
               "peak_hour", "msgs_per_turn", "starts", "closes", "files", "reactions_per_100")


def pick_samples(msgs: list, stats: dict, per_person: int = 8, seed: int = 7) -> dict:
    """사람별 대표 메시지: 리액션 많이 받은 것 3개 + 기간 전체에서 고르게 뽑은 것."""
    rng = random.Random(seed)
    by_person = defaultdict(list)
    for m in msgs:
        if excluded_reason(m) is None and len(m["text"]) <= 90 and "\n" not in m["text"] and informative(m["text"]):
            by_person[m["author"]].append(m)
    out = {}
    for p in (x["name"] for x in stats["people"]):
        pool = by_person[p]
        top = sorted(pool, key=lambda m: (-m["reaction_total"], m["id"]))[:3]
        rest = [m for m in pool if m not in top]
        step = max(len(rest) // (per_person - len(top)), 1)
        spread = [rest[min(i * step + rng.randrange(step), len(rest) - 1)] for i in range(per_person - len(top))] if rest else []
        out[p] = sorted(top + spread, key=lambda m: m["id"])
    return out


def pick_scenes(msgs: list, stats: dict, count: int = 3) -> list:
    """반응이 많았던 장면과, 질문·받아치기가 오간 장면을 함께 고른다."""
    scenes = []
    used_ids = set()

    def add_window(center):
        start, stop = max(0, center - 4), min(len(msgs), center + 5)
        if any(index in used_ids for index in range(start, stop)):
            return
        center_time = msgs[center]["dt"]
        window = [
            message for message in msgs[start:stop]
            if abs((message["dt"] - center_time).total_seconds()) <= 1800
            and message["text"] and excluded_reason(message) is None
        ]
        if len({message["author"] for message in window}) >= 2:
            scenes.append(window)
            used_ids.update(range(start, stop))

    for top in stats["top_reacted"]:
        add_window(top["id"])
        if len(scenes) >= min(3, (count + 1) // 2):
            break

    transitions = []
    for index, current in enumerate(msgs[1:], start=1):
        previous = msgs[index - 1]
        if (current["author"] == previous["author"] or (current["dt"] - previous["dt"]).total_seconds() > 1800
                or excluded_reason(previous) is not None or excluded_reason(current) is not None):
            continue
        question = previous["text"].rstrip().endswith(("?", "？"))
        response = any(marker in current["text"] for marker in ("아니", "벌써", "했어", "해버", "ㅋㅋ", "됐", "그럼"))
        if question or response:
            transitions.append((-(2 * question + response), index))

    for _, index in sorted(transitions):
        if len(scenes) >= count:
            break
        add_window(index)
    return scenes


def build_payload(msgs: list, stats: dict, masker: Masker | None, max_people: int = 12) -> dict:
    """masker 가 있으면 가명·가림 처리본을, 없으면 실명 그대로를 만든다 (둘의 구조와 순서는 같다)."""
    who = masker.who if masker else (lambda name: name)
    txt = masker.text if masker else (lambda t: t)
    samples = pick_samples(msgs, stats)
    room = dict(stats["room"])
    room.pop("chars", None)
    people = []
    for ps in stats["people"][:max_people]:
        row = {"id": who(ps["name"]), **{key: ps[key] for key in PERSON_KEYS}}
        row["talks_most_after"] = who(ps["talks_most_after"]["name"]) if ps["talks_most_after"] else None
        row["pet_words"] = [txt(w["word"]) for w in ps["pet_words"]]
        row["badges"] = [{"title": b["title"], "value": b["value"], "basis": b["basis"]}
                         for b in stats["badges"] if b["name"] == ps["name"]]
        row["samples"] = [txt(m["text"]) for m in samples[ps["name"]]]
        people.append(row)
    return {
        "room": room,
        "peak_hours": sorted(range(24), key=lambda h: -stats["hour_hist"][h])[:3],
        "people": people,
        "people_omitted": max(len(stats["people"]) - max_people, 0),
        "top_reacted": [{"who": who(t["name"]), "text": txt(t["text"]), "reactions": t["reactions"]}
                        for t in stats["top_reacted"]
                        if 3 <= len(t["text"]) <= 200 and excluded_reason(msgs[t["id"]]) is None][:8],
        "scenes": [[{"who": who(m["author"]), "text": txt(m["text"])[:160]} for m in scene]
                   for scene in pick_scenes(msgs, stats, count=10)],
    }


def quote_texts(payload: dict) -> list:
    """payload 안의 인용 가능한 문장들 (순서 고정). 가명본과 실명본을 같은 순서로 짝지을 때 쓴다."""
    return ([s for p in payload["people"] for s in p["samples"]]
            + [t["text"] for t in payload["top_reacted"]]
            + [m["text"] for scene in payload["scenes"] for m in scene])


def build_unmask(named: dict, masked: dict, masker: Masker) -> dict:
    """결과 화면에서 가명을 이름으로, 가린 인용문을 원문으로 되돌리는 표."""
    quotes = dict(zip(quote_texts(masked), quote_texts(named)))
    words = dict(zip((w for p in masked["people"] for w in p["pet_words"]),
                     (w for p in named["people"] for w in p["pet_words"])))
    return {"names": {pid: name for name, pid in masker.name_map.items()},
            "quotes": quotes,
            "words": {k: v for k, v in words.items() if k != v}}


def build_mask_report(msgs: list, people: list, extra_words: list) -> dict:
    """방 전체에 가림 처리를 적용했을 때의 건수 (확인 화면에 보여 준다)."""
    masker = Masker(people, extra_words)
    excluded = Counter()
    for m in msgs:
        reason = excluded_reason(m)
        if reason:
            excluded[reason] += 1
        else:
            masker.text(m["text"])
    return {"replaced": dict(masker.counts), "excluded": dict(excluded), "extra_words": list(extra_words)}


PREVIEW_KINDS = ("full_name", "given_name", "links", "mentions", "emoji_codes", "phones", "emails", "secrets", "custom")


def build_preview(msgs: list, people: list, extra_words: list, limit: int = 7) -> list:
    """확인 화면의 '원문 ↔ 보낼 내용' 예시. 가림 종류가 골고루 보이도록 최근 메시지에서 고른다."""
    masker = Masker(people, extra_words)
    rows, seen_kinds, plain = [], set(), []
    excluded_row = None
    for m in reversed(msgs[-4000:]):
        reason = excluded_reason(m)
        if reason:
            if excluded_row is None and reason != "empty":
                excluded_row = {"who": m["author"], "who_masked": masker.who(m["author"]), "excluded": True, "reason": reason,
                                "original": "", "masked": ""}
            continue
        if "\n" in m["text"] or not 6 <= len(m["text"]) <= 110:
            continue
        before = Counter(masker.counts)
        masked = masker.text(m["text"])
        kinds = [k for k in PREVIEW_KINDS if masker.counts[k] > before[k]]
        row = {"who": m["author"], "who_masked": masker.who(m["author"]), "original": m["text"], "masked": masked, "excluded": False}
        if kinds and not set(kinds) <= seen_kinds and len(rows) < limit - 2:
            seen_kinds.update(kinds)
            rows.append(row)
        elif not kinds and len(plain) < 2 and informative(m["text"]):
            plain.append(row)
        if len(rows) >= limit - 2 and len(plain) >= 2 and excluded_row:
            break
    out = plain[:1] + rows + plain[1:]
    if excluded_row:
        out.append(excluded_row)
    return out
