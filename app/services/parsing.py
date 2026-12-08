"""올린 파일을 메시지 목록으로 바꾼다.

받는 형식
  txt   'MM 채널 내보내기'가 만드는 형식 (날짜 줄, [시:분] 이름: 내용, ↳ 답글 표시, [파일 N개], :이모지:×N)
  json  'MM 채널 내보내기'의 JSON (format = mm-channel-export/1)

메시지 하나: {id, dt(시간대 없는 현지 시각), author, text, files, reactions{이모지: 개수}, reaction_total, reply_to}
"""
from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from .. import config

DATE_RE = re.compile(r"^─── (\d{4}-\d{2}-\d{2}) ───\s*$")
MSG_RE = re.compile(r"^\[(\d{2}:\d{2})\] (.*?)(\[[^\[\]]*\])?: ?(.*)$")
REPLY_RE = re.compile(r"^\s+↳ (.*?)(\[[^\[\]]*\])?: (.*)에 답글\s*$")
REACT_RE = re.compile(r"\s*:([A-Za-z0-9_+\-]+):×(\d+)")
FILE_RE = re.compile(r"\s*\[파일 (\d+)개\]")
NAME_TAG_RE = re.compile(r"\s*\[[^\[\]]*\]$")       # 이름 뒤의 [대전_6반] 같은 꼬리표


class ChatFileError(ValueError):
    """사용자에게 그대로 보여 줄 수 있는 파일 오류."""


def parse_txt(text: str) -> list:
    """txt 를 메시지 목록으로 바꾼다. 답글 표시(↳)는 바로 다음 메시지에 붙는다."""
    msgs, cur, date, pending_reply = [], None, None, None
    for line in text.split("\n"):
        line = line.rstrip("\r")
        m = DATE_RE.match(line)
        if m:
            date, cur = m.group(1), None
            continue
        m = MSG_RE.match(line)
        if m and date:
            try:
                dt = datetime.strptime(f"{date} {m.group(1)}", "%Y-%m-%d %H:%M")
            except ValueError:
                dt = None
            if dt is not None:
                cur = {"dt": dt, "author": m.group(2).strip(), "lines": [m.group(4)], "reply_to": pending_reply}
                pending_reply = None
                msgs.append(cur)
                continue
        m = REPLY_RE.match(line)
        if m:
            pending_reply = {"author": m.group(1).strip(), "snippet": m.group(3).rstrip("… ").strip()}
            cur = None
            continue
        if cur is not None:
            cur["lines"].append(line.strip())
    for i, msg in enumerate(msgs):
        body = "\n".join(msg.pop("lines")).strip()
        reactions = Counter()
        for name, n in REACT_RE.findall(body):
            reactions[name] += int(n)
        body = REACT_RE.sub("", body)
        files = sum(int(n) for n in FILE_RE.findall(body))
        body = FILE_RE.sub("", body).strip()
        msg.update(id=i, text=body, files=files, reactions=dict(reactions), reaction_total=sum(reactions.values()))
    return msgs


def parse_export_json(data: dict) -> tuple[list, str | None]:
    """'MM 채널 내보내기' JSON → (메시지 목록, 채널 이름)."""
    if not isinstance(data, dict) or not isinstance(data.get("posts"), list) or not isinstance(data.get("users"), dict):
        raise ChatFileError("'MM 채널 내보내기'로 만든 JSON 파일이 아니에요.")
    tz = ZoneInfo(config.APP_TIMEZONE)

    def name_of(user_id):
        user = data["users"].get(user_id) or {}
        return NAME_TAG_RE.sub("", str(user.get("name") or user.get("username") or "알 수 없음")).strip() or "알 수 없음"

    posts = sorted((p for p in data["posts"] if isinstance(p, dict) and "create_at" in p),
                   key=lambda p: (p["create_at"], str(p.get("id", ""))))
    by_id = {p.get("id"): p for p in posts}
    msgs = []
    for i, post in enumerate(posts):
        reactions = Counter(r.get("emoji", "?") for r in post.get("reactions") or [])
        reply_to = None
        if post.get("root_id"):
            root = by_id.get(post["root_id"])
            reply_to = ({"author": name_of(root.get("user_id")), "snippet": " ".join(str(root.get("message", "")).split())[:20]}
                        if root else {"author": "알 수 없음", "snippet": "(기간 밖 메시지)"})
        msgs.append({
            "id": i,
            "dt": datetime.fromtimestamp(post["create_at"] / 1000, timezone.utc).astimezone(tz).replace(tzinfo=None),
            "author": name_of(post.get("user_id")),
            "text": str(post.get("message") or "").replace("\r\n", "\n").strip(),
            "files": int(post.get("file_count") or 0),
            "reactions": dict(reactions),
            "reaction_total": sum(reactions.values()),
            "reply_to": reply_to,
        })
    channel = data.get("channel") or {}
    return msgs, (channel.get("display_name") or channel.get("name"))


def load_messages(filename: str, raw: bytes) -> tuple[list, dict]:
    """파일 이름과 내용으로 형식을 알아내 읽는다. → (메시지 목록, {format, label})"""
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ChatFileError("글자를 읽을 수 없어요. UTF-8 로 저장된 txt 나 JSON 파일을 올려 주세요.") from error
    stem = re.sub(r"\.(txt|json)$", "", (filename or "대화").rsplit("/", 1)[-1].rsplit("\\", 1)[-1], flags=re.I)
    if (filename or "").lower().endswith(".json") or text.lstrip().startswith("{"):
        try:
            data = json.loads(text)
        except json.JSONDecodeError as error:
            raise ChatFileError("JSON 형식이 올바르지 않아요.") from error
        msgs, channel = parse_export_json(data)
        meta = {"format": "json", "label": channel or stem}
    else:
        msgs = parse_txt(text)
        meta = {"format": "txt", "label": stem}
    if not msgs:
        raise ChatFileError("메시지를 찾지 못했어요. 'MM 채널 내보내기'로 저장한 txt 나 JSON 파일인지 확인해 주세요.")
    meta["label"] = meta["label"][:200] or "대화"
    return msgs, meta
