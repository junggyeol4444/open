"""자체 모델이 실제 Qwen3 선생에게 오래 배워서 일을 넘겨받는지 재는 긴 시험 (CI selflm-long 작업).

1) 공부: 선생(Qwen3 1.7B)에게 배울 거리를 만들게 함 (이해·대화)
2) 학습: 자체 모델을 처음부터 학습 (그 환경은 그래픽카드가 없어 CPU)
3) 두 번 반복해서 넘겨받기 조건(2번 연속)까지 가는지 보고, 일 종류별로 Qwen3 와 같은 비율을 기록
넘겨받기는 결과로 기록만 하고 통과 조건으로 걸지 않는다 (재는 시험). JARVIS_SELFLM_LONG=1 일 때만.
"""

import json
import os
import time

import pytest

from jarvis.config import Config

pytestmark = pytest.mark.skipif(os.environ.get("JARVIS_SELFLM_LONG") != "1", reason="긴 자체 모델 시험은 CI 에서만")
STUDY = float(os.environ.get("JARVIS_STUDY_MIN", "20"))
TRAIN = float(os.environ.get("JARVIS_TRAIN_MIN", "20"))


def test_distill_train_and_handoff(tmp_path):
    pytest.importorskip("torch")
    from jarvis.app import Jarvis
    from jarvis.core.part import Kind
    from jarvis.mind.corpus import read

    c = Config(home=tmp_path / "home")
    c.parts.language_model = os.environ.get("JARVIS_LANGUAGE_MODEL", c.parts.language_model)
    c.selflm.use_gpu = False
    c.selflm.min_examples = 50
    c.selflm.handoff_min = 30
    j = Jarvis(c)
    report = {}
    try:
        for rnd in (1, 2):
            t = time.time()
            st = j.study_selflm(minutes=STUDY / rnd, per_day=5000)
            report[f"study{rnd}"] = {**st, "minutes": round((time.time() - t) / 60, 1)}
            print(f"[{rnd}] 공부:", report[f"study{rnd}"], flush=True)
            rec = j.train_selflm(max_minutes=TRAIN / rnd)
            report[f"train{rnd}"] = {k: rec.get(k) for k in ("params", "steps", "tokens", "examples", "val_before", "val_after",
                                                              "scores", "handoff", "owned", "grew")}
            print(f"[{rnd}] 학습:", json.dumps(report[f"train{rnd}"], ensure_ascii=False), flush=True)
        n = sum(1 for r in read(c.data_dir, "teacher") if r.get("mode") == "understand")
        print("선생 이해 답 기록:", n)
        # 넘겨받았으면 실제로 자체 모델이 답하는지, 처음 보는 말로 확인
        router = j.registry.get(Kind.LANGUAGE)
        owned = report["train2"].get("owned") or []
        if "understand" in owned:
            from jarvis.selflm.data import to_text
            from jarvis.selflm.handoff import agree

            fresh = ["내일 아침 7시에 깨워줘", "거실 에어컨 꺼줘", "어제 받은 쿠팡 메일 찾아줘", "파이썬으로 피보나치 짜줘",
                     "이번 주 일정 뭐 있어", "삼성전자 주가 검색해줘", "고마워 잘했어", "메모장 켜", "양자역학 공부해", "다음주 화요일 3시 회의 잡아줘"]
            same = 0
            t0 = time.time()
            for f in fresh:
                s = router.student.call(mode="understand", text=f)
                tch = router.teacher.call(mode="understand", text=f)
                ok = agree("understand", to_text(s), to_text(tch))
                same += ok
                print(f"  {f} | 자체: {to_text(s)[:80]} | Qwen3: {to_text(tch)[:80]} | {'같음' if ok else '다름'}")
            report["fresh_same"] = f"{same}/{len(fresh)}"
            print("처음 보는 말에서 같은 비율:", report["fresh_same"], "/ 걸린 시간", round(time.time() - t0, 1), "초")
        (tmp_path.parent / "selflm_long_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
        print("요약:", json.dumps(report, ensure_ascii=False))
        assert report["study1"]["understand"] >= 50
        assert report["train1"]["val_after"] < report["train1"]["val_before"]
    finally:
        j.close()
