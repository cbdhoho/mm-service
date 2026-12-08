import json
from datetime import datetime

import pytest

from app.services import parsing

TXT = """
─── 2026-11-02 ───
[09:01] 정하린[테스트_1반]: 첫 줄
        둘째 줄
          들여쓴 셋째 줄
[09:02] 김도윤[테스트_1반]: ㅋㅋㅋ 인정 [파일 2개] :laughing:×3 :+1:×1
  ↳ 정하린[테스트_1반]: 첫 줄 둘째 줄…에 답글
[09:03] yuna: 답글이에요
[09:04] 박준호[테스트_1반]:  [파일 1개]

─── 2026-11-03 ───
[00:10] 정하린[테스트_1반]: 시간: 9시: 맞지?
"""


def test_txt_messages():
    msgs = parsing.parse_txt(TXT)
    assert [m["author"] for m in msgs] == ["정하린", "김도윤", "yuna", "박준호", "정하린"]     # [반] 꼬리표는 뗀다
    assert msgs[0]["text"] == "첫 줄\n둘째 줄\n들여쓴 셋째 줄"
    assert msgs[1]["text"] == "ㅋㅋㅋ 인정" and msgs[1]["files"] == 2
    assert msgs[1]["reactions"] == {"laughing": 3, "+1": 1} and msgs[1]["reaction_total"] == 4
    assert msgs[2]["reply_to"] == {"author": "정하린", "snippet": "첫 줄 둘째 줄"}
    assert msgs[3]["text"] == "" and msgs[3]["files"] == 1
    assert msgs[4]["dt"] == datetime(2026, 11, 3, 0, 10) and msgs[4]["text"] == "시간: 9시: 맞지?"
    assert [m["id"] for m in msgs] == [0, 1, 2, 3, 4]


def test_export_json():
    data = {"format": "mm-channel-export/1", "channel": {"name": "jam", "display_name": "수다방"},
            "users": {"u1": {"name": "정하린[테스트_1반]"}, "u2": {"name": "", "username": "doyun"}},
            "posts": [
                {"id": "b", "create_at": 1793577720000, "user_id": "u2", "root_id": "a", "message": "답글", "file_count": 0,
                 "reactions": [{"emoji": "heart", "user_id": "u1", "create_at": 1}, {"emoji": "heart", "user_id": "u2", "create_at": 2}]},
                {"id": "a", "create_at": 1793577660000, "user_id": "u1", "root_id": "", "message": "원글\r\n둘째 줄", "file_count": 2, "reactions": []},
                {"id": "c", "create_at": 1793577780000, "user_id": "u9", "root_id": "zzz", "message": "모르는 원글의 답글", "file_count": 0},
            ]}
    msgs, meta = parsing.load_messages("export.json", json.dumps(data).encode("utf-8"))
    assert meta == {"format": "json", "label": "수다방"}
    assert [m["author"] for m in msgs] == ["정하린", "doyun", "알 수 없음"]                 # 시각순으로 다시 줄 세운다
    assert msgs[0]["text"] == "원글\n둘째 줄" and msgs[0]["files"] == 2
    assert msgs[0]["dt"] == datetime(2026, 11, 2, 9, 1)                                    # 서울 시간으로 바꾼다
    assert msgs[1]["reactions"] == {"heart": 2} and msgs[1]["reply_to"] == {"author": "정하린", "snippet": "원글 둘째 줄"}
    assert msgs[2]["reply_to"]["snippet"] == "(기간 밖 메시지)"


@pytest.mark.parametrize("name, raw, message", [
    ("a.txt", "그냥 메모\n대화가 아님\n".encode("utf-8"), "메시지를 찾지 못했어요"),
    ("a.txt", b"\xff\xfe\x00bad", "글자를 읽을 수 없어요"),
    ("a.json", b"{not json", "JSON 형식이 올바르지 않아요"),
    ("a.json", b'{"hello": 1}', "JSON 파일이 아니에요"),
])
def test_bad_files(name, raw, message):
    with pytest.raises(parsing.ChatFileError) as error:
        parsing.load_messages(name, raw)
    assert message in str(error.value)


def test_label_from_filename():
    raw = "\n─── 2026-11-02 ───\n[09:01] 가[반]: 안녕\n".encode("utf-8")
    assert parsing.load_messages("C:\\Users\\me\\잼얘방 대화.TXT", raw)[1]["label"] == "잼얘방 대화"
