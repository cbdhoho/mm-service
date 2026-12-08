"""가림 처리: 외부 모델로 보내기 전에 이름과 개인정보를 가린다.

- 이름 → 가명(P1, P2 …). 세 글자 한글 이름은 성을 뺀 두 글자(도윤아, 하린이형)도 함께 바꾼다.
- 링크·이메일·전화번호·@멘션·이모지 코드(:이름:)·비밀값처럼 보이는 긴 문자열을 꼬리표로 바꾼다.
- 사용자가 직접 추가한 낱말(별명 등)을 [가림] 으로 바꾼다.
- 파일만 있는 메시지, 민감한 낱말·비밀값·연락처가 든 메시지는 아예 보내지도 저장하지도 않는다 (excluded_reason).

알려진 한계: 방에 없는 사람의 이름과 등록하지 않은 별명은 못 가린다.
            두 글자 이름이 다른 낱말 안에 우연히 들어 있으면 그 부분도 바뀐다.
"""
from __future__ import annotations

import re
from collections import Counter

from .stats import INLINE_EMOJI_RE, MENTION_RE, URL_RE

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE_RE = re.compile(r"01[016789][- .]?\d{3,4}[- .]?\d{4}")
# 토큰·API 키처럼 보이는 것: 영문과 숫자가 섞인 24자 이상의 덩어리
SECRET_RE = re.compile(r"(?<![A-Za-z0-9_\-])(?=[A-Za-z0-9_\-]*\d)(?=[A-Za-z0-9_\-]*[A-Za-z])[A-Za-z0-9_\-]{24,}(?![A-Za-z0-9_\-])")
HANGUL_NAME_RE = re.compile(r"[가-힣]{3}")
SENSITIVE_WORDS = ("대외비", "비밀번호", "비번", "계좌", "주민번호", "주민등록")
MAX_EXTRA_WORDS = 30


def clean_extra_words(raw: str | list | None) -> list:
    """사용자가 넣은 '추가로 가릴 낱말'을 정리한다 (쉼표·줄바꿈으로 구분, 2~30자, 최대 30개)."""
    parts = raw if isinstance(raw, list) else re.split(r"[,\n]", raw or "")
    words = []
    for part in parts:
        word = str(part).strip()
        if 2 <= len(word) <= 30 and word not in words:
            words.append(word)
    return words[:MAX_EXTRA_WORDS]


class Masker:
    """실명 → 가명, 개인정보 → 꼬리표. 바꾼 건수를 종류별로 센다 (counts)."""

    def __init__(self, people: list, extra_words: list | None = None):
        self.name_map = {name: f"P{i}" for i, name in enumerate(people, start=1)}
        self.extra_words = sorted(extra_words or [], key=len, reverse=True)
        self.counts = Counter()
        pairs = []
        for name, pid in self.name_map.items():
            if len(name) >= 2:
                pairs.append((name, pid, "full_name"))
            if HANGUL_NAME_RE.fullmatch(name):
                pairs.append((name[1:], pid, "given_name"))
        self.pairs = sorted(pairs, key=lambda pair: -len(pair[0]))

    def text(self, text: str) -> str:
        def sub(pattern, label, kind, value):
            replaced, n = pattern.subn(label, value)
            self.counts[kind] += n
            return replaced
        text = sub(URL_RE, "[링크]", "links", text)
        text = sub(EMAIL_RE, "[이메일]", "emails", text)
        text = sub(PHONE_RE, "[전화번호]", "phones", text)
        text = sub(MENTION_RE, "[멘션]", "mentions", text)
        text = sub(INLINE_EMOJI_RE, "[이모지]", "emoji_codes", text)
        text = sub(SECRET_RE, "[비밀값]", "secrets", text)
        for word in self.extra_words:
            n = text.count(word)
            if n:
                self.counts["custom"] += n
                text = text.replace(word, "[가림]")
        for name, pid, kind in self.pairs:
            n = text.count(name)
            if n:
                self.counts[kind] += n
                text = text.replace(name, pid)
        return text

    def who(self, name: str) -> str:
        return self.name_map.get(name, "P?")


def excluded_reason(message: dict):
    """외부로 보내지 않는 메시지면 이유를, 보내도 되면 None 을 돌려준다.

    제외된 메시지는 대표 메시지·장면·리액션 상위·미리보기 어디에도 쓰이지 않으므로 DB 에도 남지 않는다.
    """
    text = message["text"]
    if not text:
        return "file_only" if message["files"] else "empty"
    if any(word in text for word in SENSITIVE_WORDS):
        return "sensitive_word"
    if SECRET_RE.search(URL_RE.sub(" ", text)):
        return "secret"
    if PHONE_RE.search(text) or EMAIL_RE.search(text):
        return "contact"
    return None
