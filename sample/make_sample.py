#!/usr/bin/env python3
"""샘플 대화 만들기. 가상의 여섯 명이 두 달 동안 나눈 대화를 'MM 채널 내보내기' txt 형식으로 만든다.

    python sample/make_sample.py        → sample/sample_chat.txt

이름과 내용은 모두 지어낸 것이다. 실제 대화 없이 화면을 눌러 보거나 발표에서 시연할 때 쓴다.
사람마다 버릇을 다르게 줘서(질문, ㅋㅋ, 긴 글, 짤, 아침, 한 방) 칭호와 분석 글이 갈리게 했다.
가림 처리가 보이도록 이름 부르기, 링크, 전화번호, 이모지 코드, 별명('제육왕'), 토큰처럼 생긴 문자열도 섞었다.
"""
import random
from datetime import datetime, timedelta
from pathlib import Path

TAG = "[테스트_1반]"
PEOPLE = ["정하린", "김도윤", "이서아", "박준호", "최민재", "한유나"]
WEIGHTS = {"정하린": 24, "김도윤": 26, "이서아": 14, "박준호": 16, "최민재": 13, "한유나": 7}

COMMON = [
    "오늘 점심 뭐 먹지", "제육 어때", "돈가스 먹고 싶다", "나는 아무거나 괜찮아", "구내식당 줄 길던데", "커피 사러 갈 사람",
    "과제 다 했어?", "아직 반도 못 했어", "오늘까지였나", "내일까지야", "발표 순서 정해졌어?", "우리 조 세 번째래",
    "오늘 수업 어렵다", "나만 이해 못 한 거 아니지", "쉬는 시간 언제야", "집에 가고 싶다", "오늘 끝나고 스터디 할 거지",
    "스터디룸 예약했어", "5시에 보자", "나 조금 늦을 듯", "천천히 와", "수고했어 다들", "내일 봐", "주말에 뭐 해",
    "프로젝트 주제 정해야 하는데", "카프카 설정 또 터졌어", "도커 다시 띄우니까 됨", "왜 내 컴퓨터에서만 안 되지", "재부팅하니까 되네",
    "배포 성공했다", "버그 찾았어", "이거 어제 됐던 건데", "커밋 메시지 좀 잘 쓰자", "머지 충돌 났어", "내가 풀게",
]
PERSONA = {
    "정하린": ["이거 왜 이런 거야?", "오늘 뭐 먹을 거야?", "이건 어떻게 하는 거야?", "다들 어디야?", "과제 범위가 어디까지야?", "진짜야?",
               "누가 설명 좀 해 줄 수 있어?", "이거 나만 안 돼?", "몇 시에 모여?", "도윤아 너 어디까지 했어?", "서아야 자료 어디 있어?", "그럼 내일 하는 거 맞지?"],
    "김도윤": ["ㅋㅋㅋㅋㅋㅋ", "제육은 매일 먹어도 됨 ㅋㅋㅋ", "아 ㅋㅋㅋㅋ 진짜", "ㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋ 미쳤다", "오늘도 제육 간다 ㅋㅋ", "인정 ㅋㅋㅋ",
               "ㅋㅋㅋㅋ 준호 또 짤 올리네", "나 제육왕 맞음 ㅋㅋㅋㅋ", "ㅋㅋㅋ 아니 그게 아니라", "민재 형 아침부터 열심이네 ㅋㅋ", "개웃기네 ㅋㅋㅋㅋㅋ", "ㅋㅋ 일단 밥부터"],
    "이서아": ["정리해 봤는데, 오늘 할 일은 발표 자료 초안이랑 데이터 정리 두 가지야. 자료는 내가 틀을 잡을게.", "스터디 자료 올렸어 https://example.com/study/week3 확인해 줘",
               "어제 회의 내용 정리하면, 주제는 정했고 역할 분담은 내일 하기로 했어.", "내 생각에는 일정이 빠듯해서 기능을 하나 줄이는 게 좋을 것 같아.",
               "참고 링크 남길게 https://example.com/docs/kafka-setup", "하린아 그 부분은 문서 3장에 있어. 표로 정리해 둔 게 있어서 그거 보면 될 거야.",
               "다음 주 일정 공유할게. 월요일 주제 발표, 수요일 중간 점검, 금요일 최종 제출이야.", "오류 원인 찾았어. 환경 변수 이름이 달라서 그랬던 거라 설정 파일만 고치면 돼."],
    "박준호": ["이거 봐", "오늘의 짤", "이게 맞냐", "출근길 상황", "점심 인증", "현재 내 화면", "이 상태임", "웃긴 거 찾음"],
    "최민재": ["좋은 아침", "다들 일어났어?", "오늘 9시 시작이야", "나 벌써 도착함", "오늘 할 일 정리하고 시작하자", "아침 먹고 온 사람", "출석 체크 잊지 마",
               "오늘도 화이팅하자", "지하철 지연이래 다들 조심", "일찍 온 김에 자리 맡아 둘게"],
    "한유나": ["(조용히 커피를 내려놓으며)", "그건 내일의 내가 하겠지", "버그가 아니라 기능이야", "제육은 죄가 없어", "회의는 짧을수록 좋다",
               "일단 저장부터 하자", "오늘의 교훈: 백업", "나는 다 봤다", "그 코드 내가 짰는데 나도 몰라"],
}
REACTIONS = ["laughing", "+1", "heart", "tada", "eyes", "doyun_jeyuk"]


def main() -> None:
    rng = random.Random(20261207)
    start = datetime(2026, 10, 5)
    lines = []
    posts = []          # (작성자, 본문) — 답글 대상 고를 때 쓴다

    def emit(now, who, body, reply_to=None, files=0, reactions=None):
        if reply_to:
            lines.append(f"  ↳ {reply_to[0]}{TAG}: {reply_to[1][:20]}…에 답글")
        text = body
        if files:
            text += f" [파일 {files}개]"
        for emoji, n in (reactions or {}).items():
            text += f" :{emoji}:×{n}"
        first, *rest = text.split("\n")
        lines.append(f"[{now:%H:%M}] {who}{TAG}: {first}")
        lines.extend("        " + line for line in rest)
        posts.append((who, body))

    for day in range(60):
        date = start + timedelta(days=day)
        if date.weekday() >= 5 and rng.random() < 0.85:
            continue
        lines.append("")
        lines.append(f"─── {date:%Y-%m-%d} ───")
        day_posts_start = len(posts)
        for hour in rng.sample([8, 9, 10, 12, 13, 15, 16, 17, 21], k=rng.randint(3, 6)):
            now = date.replace(hour=hour, minute=rng.randint(0, 40))
            opener = "최민재" if hour <= 9 and rng.random() < 0.75 else rng.choices(PEOPLE, [WEIGHTS[p] for p in PEOPLE])[0]
            for i in range(rng.randint(6, 22)):
                who = opener if i == 0 else rng.choices(PEOPLE, [WEIGHTS[p] for p in PEOPLE])[0]
                now += timedelta(minutes=rng.choice([0, 0, 0, 1, 1, 2]))
                body = rng.choice(PERSONA[who]) if rng.random() < 0.6 else rng.choice(COMMON)
                files = 1 if (who == "박준호" and rng.random() < 0.45) or rng.random() < 0.01 else 0
                reactions = {}
                chance = {"한유나": 0.45, "김도윤": 0.06}.get(who, 0.04)
                if rng.random() < chance:
                    for emoji in rng.sample(REACTIONS, rng.choice([1, 1, 2])):
                        reactions[emoji] = rng.randint(1, 5 if who == "한유나" else 3)
                reply_to = None
                recent = posts[max(day_posts_start, len(posts) - 12):]
                if recent and rng.random() < (0.25 if who == "한유나" else 0.03):
                    reply_to = rng.choice(recent)
                emit(now, who, body, reply_to, files, reactions)
                if who == "김도윤" and rng.random() < 0.35:        # 연달아 보내는 버릇
                    emit(now, who, rng.choice(["ㅋㅋㅋㅋ", "아 ㅋㅋ", "진짜로", "ㅋㅋㅋㅋㅋㅋㅋ"]))

    # 가림 처리와 제외가 보이도록 넣는 몇 줄 (마지막 날 저녁)
    last = start + timedelta(days=59, hours=20)
    lines.append("")
    lines.append(f"─── {last:%Y-%m-%d} ───")
    emit(last, "정하린", "스터디룸 와이파이 비밀번호 뭐였지?")
    emit(last + timedelta(minutes=1), "이서아", "그건 여기 말고 개인 메시지로 보낼게")
    emit(last + timedelta(minutes=2), "박준호", "테스트 키 이거 맞아? sk-test-abcdEFGH1234ijklMNOP5678")
    emit(last + timedelta(minutes=3), "이서아", "키는 채팅에 올리면 안 돼. 지우고 새로 발급받자.", reactions={"+1": 4})
    emit(last + timedelta(minutes=4), "최민재", "내일 못 오는 사람은 010-0000-0000 으로 연락 줘 @harin @doyun")
    emit(last + timedelta(minutes=5), "김도윤", "넵 ㅋㅋㅋ :doyun_jeyuk: 제육왕 퇴근합니다")
    emit(last + timedelta(minutes=6), "한유나", "제육왕은 퇴근해도 제육은 남는다", reactions={"laughing": 5, "tada": 2})

    out = Path(__file__).resolve().parent / "sample_chat.txt"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{out}: 메시지 {len(posts):,}개")


if __name__ == "__main__":
    main()
