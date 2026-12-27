"""165: '아니 내 생일 4월 5일이야'는 기억을 고침 (예전 기억은 남김), 'A 아니고 B로 고쳐'는 B만 남김, '내 이름 뭐야'는 설정의 이름으로 답함."""
from jarvis.app import Jarvis


def test_correct_and_name(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    j.handle("내 생일은 3월 5일이야 기억해")
    out = j.handle("아니 내 생일 4월 5일이야")
    assert "고쳤어요" in out and "내 생일: 4월 5일" in out
    assert "4월 5일" in j.handle("내 생일 언제야")
    out = j.handle("내 생일 4월 5일 아니고 5월 5일로 고쳐")
    assert out.endswith("남겨 뒀어요)") and "내 생일: 5월 5일'" in out and "아니고" not in out.split("→")[1]
    assert "고쳤어요" not in j.handle("아니 내 차 번호 모르겠어")   # 기억 없는 것·모르겠다는 말은 고치지 않음
    assert j.handle("내 이름 뭐야").startswith(f"{cfg.connect.my_name} 님이에요")
    assert j.handle("나 누구야").startswith(f"{cfg.connect.my_name} 님이에요")
    j.close()
