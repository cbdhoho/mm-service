from app.services.masking import Masker, clean_extra_words, excluded_reason


def msg(text, files=0):
    return {"text": text, "files": files}


def test_names_and_personal_data():
    m = Masker(["김도윤", "정하린", "yuna"], ["제육왕"])
    out = m.text("도윤아 김도윤 봤어? yuna 는 https://example.com/a?b=1 보고 a@b.com 010-1234-5678 @harin :potato_doyun: 제육왕")
    assert out == "P1아 P1 봤어? P3 는 [링크] 보고 [이메일] [전화번호] [멘션] [이모지] [가림]"
    assert m.counts == {"links": 1, "emails": 1, "phones": 1, "mentions": 1, "emoji_codes": 1, "secrets": 0,
                        "custom": 1, "full_name": 2, "given_name": 1}
    assert m.who("정하린") == "P2" and m.who("없는 사람") == "P?"


def test_secret_like_strings():
    m = Masker(["가나", "다라"])
    assert m.text("키는 sk-test-abcdEFGH1234ijklMNOP5678 야") == "키는 [비밀값] 야"
    assert m.text("ㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋ") == "ㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋㅋ"      # 한글은 건드리지 않는다
    assert m.text("internationalizationandlocalization") == "internationalizationandlocalization"   # 숫자가 없으면 그대로


def test_two_letter_names_are_not_split():
    m = Masker(["민재", "A"])                 # 세 글자 한글 이름만 성을 뗀다. 한 글자 이름은 바꾸지 않는다
    assert m.text("민재야 A 는 뭐해") == "P1야 A 는 뭐해"


def test_excluded_reason():
    assert excluded_reason(msg("", files=1)) == "file_only"
    assert excluded_reason(msg("")) == "empty"
    assert excluded_reason(msg("와이파이 비밀번호 뭐였지")) == "sensitive_word"
    assert excluded_reason(msg("키 이거 맞아? sk-test-abcdEFGH1234ijklMNOP5678")) == "secret"
    assert excluded_reason(msg("010-0000-0000 으로 연락 줘")) == "contact"
    assert excluded_reason(msg("자료는 https://example.com/very-long-path-0123456789abcdefghij 에 있어")) is None   # 링크는 가리기만 한다
    assert excluded_reason(msg("오늘 점심 뭐 먹지")) is None


def test_clean_extra_words():
    assert clean_extra_words(" 감자, 감쟈\n감자 , 가 ,") == ["감자", "감쟈"]            # 중복·한 글자 제거
    assert len(clean_extra_words(",".join(f"낱말{i}" for i in range(50)))) == 30
