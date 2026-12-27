"""173: '30초 뒤에 라면 알려줘', '10분 있다가 알려줘', '오 분 지나면 알려줘'도 알림으로 맞춤 (전에는 대화로 갔음), 대답의 시간은 '30초 뒤', '1분 30초 뒤'처럼. 타이머·알림 말 187개는 tests/tools/timer_fuzz.py."""
import time

from jarvis.app import Jarvis


def test_more_delays(cfg):
    j = Jarvis(cfg, register_parts=False, ask=lambda q: True)
    for t, secs, word, said in (("30초 뒤에 라면 알려줘", 30, "라면", "30초 뒤"), ("10분 있다가 알려줘", 600, "알림", "10분 뒤"),
                                ("오 분 지나면 알려줘", 300, "알림", "5분 뒤"), ("1분 30초 후에 빨래하라고 알려줘", 90, "빨래", "1분 30초 뒤")):
        before = {r[0] for r in j.memory.pending_reminders()}
        t0 = time.time()
        out = j.handle(t)
        rows = [r for r in j.memory.pending_reminders() if r[0] not in before]
        assert len(rows) == 1 and abs(rows[0][1] - t0 - secs) < 3 and word in rows[0][2], (t, out, rows)
        assert out.startswith(said), out
    j.close()
