"""대화 통계. LLM 없이 코드로만 계산한다 (같은 파일이면 항상 같은 숫자).

사람별 지표, 칭호, 시간대·날짜별 메시지 수, 누가 누구 다음에 말하는지, 리액션 상위 메시지를 만든다.
"""
from __future__ import annotations

import math
import re
from collections import Counter, defaultdict

INLINE_EMOJI_RE = re.compile(r":([a-z0-9_+\-]{2,}):")
URL_RE = re.compile(r"https?://\S+")
MENTION_RE = re.compile(r"@[A-Za-z0-9_.\-]+")
TOKEN_RE = re.compile(r"[가-힣A-Za-z0-9]{2,}")
KK_RUN_RE = re.compile(r"ㅋ{2,}")
NOISE_RE = re.compile(r"[ㅋㅎㅠㅜㄷㄱㅇㄴ\s\W_]+")

SESSION_GAP_MIN = 30   # 이만큼 조용하면 새 대화로 본다
TURN_GAP_MIN = 3       # 같은 사람이 이 안에 이어 보낸 메시지는 한 차례로 묶는다
NIGHT_HOURS = range(0, 6)


def strip_markup(text: str) -> str:
    """링크·멘션·이모지 코드(:name:)를 뺀 글."""
    return INLINE_EMOJI_RE.sub(" ", MENTION_RE.sub(" ", URL_RE.sub(" ", text)))


def informative(text: str) -> bool:
    """대표 메시지로 쓸 만한가: ㅋ·이모지뿐인 메시지를 빼고 낱말이 2개 이상인 것."""
    return len(TOKEN_RE.findall(strip_markup(text))) >= 2 and len(NOISE_RE.sub("", strip_markup(text))) >= 5


def compute_stats(msgs: list) -> dict:
    people = [a for a, _ in Counter(m["author"] for m in msgs).most_common()]
    total = len(msgs)
    per = {p: defaultdict(int) for p in people}
    lengths, kk_runs = defaultdict(list), defaultdict(list)
    hours = {p: Counter() for p in people}
    inline_emoji = {p: Counter() for p in people}
    tokens = {p: Counter() for p in people}
    hour_hist, weekday_hist, daily = Counter(), Counter(), Counter()
    monthly = defaultdict(Counter)

    for m in msgs:
        p, text, dt = m["author"], m["text"], m["dt"]
        s = per[p]
        s["msgs"] += 1
        s["files"] += m["files"]
        s["reactions_received"] += m["reaction_total"]
        s["links"] += len(URL_RE.findall(text))
        s["kk_chars"] += text.count("ㅋ")
        runs = KK_RUN_RE.findall(text)
        if runs:
            s["kk_msgs"] += 1
            kk_runs[p].append(max(len(r) for r in runs))
        if "?" in text or "？" in text:
            s["questions"] += 1
        if dt.hour in NIGHT_HOURS:
            s["night_msgs"] += 1
        if dt.hour < 10:
            s["morning_msgs"] += 1
        if m["reply_to"]:
            s["thread_replies_sent"] += 1
            if m["reply_to"]["author"] in per:
                per[m["reply_to"]["author"]]["thread_replies_received"] += 1
        if text:
            lengths[p].append(len(text))
        hours[p][dt.hour] += 1
        hour_hist[dt.hour] += 1
        weekday_hist[dt.weekday()] += 1
        daily[dt.strftime("%Y-%m-%d")] += 1
        monthly[dt.strftime("%Y-%m")][p] += 1
        inline_emoji[p].update(INLINE_EMOJI_RE.findall(text))
        tokens[p].update(TOKEN_RE.findall(strip_markup(text)))

    # 차례(turn)와 대화(session): 누가 시작하고, 누가 누구 다음에 말하는지
    turns = []
    for m in msgs:
        gap = (m["dt"] - turns[-1]["end"]).total_seconds() / 60 if turns else None
        if turns and turns[-1]["author"] == m["author"] and gap <= TURN_GAP_MIN:
            turns[-1]["end"] = m["dt"]
            turns[-1]["n"] += 1
        else:
            turns.append({"author": m["author"], "start": m["dt"], "end": m["dt"], "n": 1,
                          "new_session": gap is None or gap >= SESSION_GAP_MIN})
    follows = {p: Counter() for p in people}       # follows[B][A]: A 다음에 B 가 말한 횟수
    sessions = 0
    longest_gap = {"minutes": 0}
    for i, t in enumerate(turns):
        per[t["author"]]["turns"] += 1
        if t["new_session"]:
            sessions += 1
            per[t["author"]]["starts"] += 1
            if i:
                per[turns[i - 1]["author"]]["closes"] += 1
                gap = (t["start"] - turns[i - 1]["end"]).total_seconds() / 60
                if gap > longest_gap["minutes"]:
                    longest_gap = {"minutes": int(gap), "from": turns[i - 1]["end"].strftime("%Y-%m-%d %H:%M"),
                                   "to": t["start"].strftime("%Y-%m-%d %H:%M")}
        elif i and turns[i - 1]["author"] != t["author"]:
            follows[t["author"]][turns[i - 1]["author"]] += 1
    per[turns[-1]["author"]]["closes"] += 1

    # 말버릇: 다른 사람보다 유난히 자주 쓰는 낱말 (로그 오즈)
    all_tokens = Counter()
    for c in tokens.values():
        all_tokens.update(c)
    vocab, grand = len(all_tokens), sum(all_tokens.values())
    pet_words = {}
    for p in people:
        mine, n_mine = tokens[p], sum(tokens[p].values())
        scored = []
        for tok, c in mine.items():
            if c < 20:
                continue
            rest = all_tokens[tok] - c
            score = math.log((c + 0.5) / (n_mine + 0.5 * vocab)) - math.log((rest + 0.5) / (grand - n_mine + 0.5 * vocab))
            scored.append((score, c, tok))
        pet_words[p] = [{"word": tok, "count": c} for _, c, tok in sorted(scored, reverse=True)[:8]]

    people_stats = []
    for p in people:
        s, n = per[p], per[p]["msgs"]
        target = follows[p].most_common(1)
        people_stats.append({
            "name": p, "msgs": n, "share_pct": round(100 * n / total, 1),
            "avg_len": round(sum(lengths[p]) / max(len(lengths[p]), 1), 1),
            "kk_msg_pct": round(100 * s["kk_msgs"] / n, 1), "kk_chars": s["kk_chars"],
            "longest_kk": max(kk_runs[p], default=0),
            "question_pct": round(100 * s["questions"] / n, 1),
            "night_pct": round(100 * s["night_msgs"] / n, 1),
            "morning_pct": round(100 * s["morning_msgs"] / n, 1),
            "peak_hour": hours[p].most_common(1)[0][0],
            "msgs_per_turn": round(n / max(s["turns"], 1), 2),
            "starts": s["starts"], "closes": s["closes"],
            "files": s["files"], "files_per_100": round(100 * s["files"] / n, 2), "links": s["links"],
            "reactions_received": s["reactions_received"],
            "reactions_per_100": round(100 * s["reactions_received"] / n, 2),
            "thread_replies_sent": s["thread_replies_sent"], "thread_replies_received": s["thread_replies_received"],
            "thread_replies_per_100": round(100 * s["thread_replies_sent"] / n, 2),
            "talks_most_after": {"name": target[0][0], "count": target[0][1]} if target else None,
            "top_inline_emoji": [e for e, _ in inline_emoji[p].most_common(3)],
            "pet_words": pet_words[p],
        })

    # 규칙으로 정하는 칭호 (LLM 없이). 최고값만 보면 말이 많은 한 사람이 독식하므로,
    # 사람마다 "방 평균에서 가장 튀는 지표" 하나를 겹치지 않게 준다 (표준점수가 큰 조합부터 배정).
    badge_rules = [
        ("수다왕", "msgs", "메시지 수"), ("ㅋ 부자", "kk_msg_pct", "ㅋㅋ가 들어간 메시지 비율(%)"),
        ("최장 ㅋ 기록 보유자", "longest_kk", "한 번에 가장 길게 친 ㅋ 개수"),
        ("물음표 담당", "question_pct", "물음표가 들어간 메시지 비율(%)"),
        ("연타왕", "msgs_per_turn", "한 번 말할 때 연달아 보내는 메시지 수"),
        ("대화 여는 사람", "starts", "조용하던 방에서 먼저 말 꺼낸 횟수"), ("막타 담당", "closes", "대화의 마지막 메시지 횟수"),
        ("짤 장인", "files_per_100", "메시지 100개당 올린 파일 수"),
        ("리액션 수집가", "reactions_per_100", "메시지 100개당 받은 리액션 수"),
        ("장문러", "avg_len", "메시지 평균 글자 수"), ("답글 장인", "thread_replies_per_100", "메시지 100개당 답글 수"),
        ("아침반", "morning_pct", "오전 10시 전 메시지 비율(%)"),
    ]
    scored = []
    for title, key, desc in badge_rules:
        values = [x[key] for x in people_stats]
        mean = sum(values) / len(values)
        sd = (sum((v - mean) ** 2 for v in values) / len(values)) ** 0.5
        if sd == 0:
            continue
        scored += [((x[key] - mean) / sd, title, key, desc, x) for x in people_stats]
    badges, used_people, used_titles = [], set(), set()
    for z, title, key, desc, x in sorted(scored, key=lambda t: -t[0]):
        if x["name"] in used_people or title in used_titles:
            continue
        used_people.add(x["name"])
        used_titles.add(title)
        badges.append({"title": title, "name": x["name"], "value": x[key], "basis": desc, "z": round(z, 2)})

    busiest = max(daily.items(), key=lambda kv: kv[1])
    top_reacted = sorted((m for m in msgs if m["reaction_total"] and m["text"]),
                         key=lambda m: (-m["reaction_total"], m["id"]))[:10]
    return {
        "room": {
            "messages": total, "people": len(people), "chars": sum(len(m["text"]) for m in msgs),
            "first_day": msgs[0]["dt"].strftime("%Y-%m-%d"), "last_day": msgs[-1]["dt"].strftime("%Y-%m-%d"),
            "active_days": len(daily), "per_active_day": round(total / len(daily)),
            "busiest_day": {"date": busiest[0], "messages": busiest[1]},
            "sessions": sessions, "longest_silence": longest_gap,
            "files": sum(m["files"] for m in msgs), "reactions": sum(m["reaction_total"] for m in msgs),
            "thread_replies": sum(1 for m in msgs if m["reply_to"]),
            "kk_msg_pct": round(100 * sum(per[p]["kk_msgs"] for p in people) / total, 1),
        },
        "people": people_stats,
        "badges": badges,
        "hour_hist": [hour_hist.get(h, 0) for h in range(24)],
        "weekday_hist": [weekday_hist.get(d, 0) for d in range(7)],
        "daily": sorted(daily.items()),
        "monthly": {month: dict(c) for month, c in sorted(monthly.items())},
        "follows": {b: dict(follows[b]) for b in people},
        "top_reacted": [{"id": m["id"], "name": m["author"], "text": m["text"], "reactions": m["reaction_total"],
                         "when": m["dt"].strftime("%Y-%m-%d %H:%M")} for m in top_reacted],
    }
