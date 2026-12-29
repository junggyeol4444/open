"""282묶음: 말 알아듣기 속도. 파이썬 re 모듈이 컴파일한 정규식을 512개까지만 기억해서 (re._MAXCACHE)
understand.py 의 정규식 1,000개 넘게를 매번 다시 컴파일했음 (말 하나에 약 0.13초, 파이썬 3.11 측정). 기억 칸을 8192로 늘려 약 0.001초."""
import re
import time

import jarvis  # noqa: F401  (기억 칸을 늘리는 곳)
from jarvis.mind.understand import rule_understand as r


def test_regex_cache_big_enough():
    assert re._MAXCACHE >= 4096
    words = ["내일 오후 3시 치과 일정 추가해줘", "거실 불 꺼", "오늘 날씨", "마크 밴 steve", "유튜브 틀고 볼륨 20"]
    for w in words:
        r(w)
    t = time.time()
    for _ in range(3):
        for w in words:
            r(w)
    assert (time.time() - t) / 15 < 0.05   # 전에는 0.1초 넘게 걸렸음 (넉넉하게 잡음)
