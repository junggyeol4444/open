"""99묶음: Jarvis.close() 를 두 번, 또 두 스레드에서 같이 불러도 오류가 나지 않음 (GitHub 윈도우 시험 test_history_survives_restart 가 'closed database' 로 실패했음)."""
import threading

from jarvis.app import Jarvis


def test_close_twice(cfg):
    j = Jarvis(cfg, register_parts=False)
    j.handle("이거 기억해 닫기 시험 문장")
    errs = []

    def c():
        try:
            j.close()
        except Exception as e:   # noqa: BLE001
            errs.append(e)

    ts = [threading.Thread(target=c) for _ in range(4)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    j.close()
    assert errs == []
