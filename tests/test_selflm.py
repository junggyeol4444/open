"""자체 언어 모델: 처음부터 학습, 배운 걸 유지한 채 커지기, 일 종류별 점수와 넘겨받기."""

import pytest

torch = pytest.importorskip("torch")

from jarvis.app import Jarvis  # noqa: E402
from jarvis.mind.corpus import append  # noqa: E402
from jarvis.selflm.handoff import agree, char_f  # noqa: E402
from jarvis.selflm.model import SelfLM, add_heads, add_layer, grow_step, widen_mlp, widen_model  # noqa: E402


def _rand_model():
    torch.manual_seed(0)
    m = SelfLM()
    with torch.no_grad():
        for p in m.parameters():
            p.add_(torch.randn_like(p) * 0.05)
    return m


@pytest.mark.parametrize("grow", [add_layer, lambda m: widen_mlp(m, 768), lambda m: add_heads(m, 2),
                                  lambda m: widen_model(m, 192)])
def test_growth_keeps_what_was_learned(grow):
    m = _rand_model()
    x = torch.randint(0, 256, (2, 50))
    before, _ = m(x)
    n0 = m.n_params()
    grow(m)
    after, _ = m(x)
    assert m.n_params() > n0  # 실제로 커짐
    assert float((after - before).abs().max().detach()) < 1e-3  # 답은 그대로


def test_grown_model_keeps_learning():
    m = _rand_model()
    x = torch.randint(0, 256, (4, 40))
    for stage in range(3):
        m, _ = grow_step(m, stage)
    opt = torch.optim.AdamW(m.parameters(), lr=1e-3)
    _, l0 = m(x[:, :-1], x[:, 1:])
    for _ in range(30):
        _, loss = m(x[:, :-1], x[:, 1:])
        opt.zero_grad()
        loss.backward()
        opt.step()
    assert float(loss) < float(l0) * 0.8  # 커진 뒤에도 계속 배움


def test_agree_rules():
    assert agree("understand", '{"intent": "chat"}', '{"intent":"chat","goal":"x"}')
    assert not agree("decide", '{"do": "click", "number": 2}', '{"do": "click", "number": 3}')
    assert agree("chat", "안녕하세요 정결 님", "안녕하세요 정결 님")
    assert char_f("abc", "xyz") == 0.0


def test_sleep_trains_selflm_and_learns_to_copy_teacher(cfg):
    """선생(Qwen3) 답을 따라 하도록 처음부터 배우는지: 짧은 규칙 데이터로 학습 후 점수가 오른다."""
    sc = cfg.selflm
    sc.min_examples = 50
    sc.max_steps = 400
    sc.sleep_minutes = 3
    sc.batch_size = 32
    sc.lr = 3e-3
    sc.use_gpu = False
    sc.handoff_min = 5
    sc.handoff_confirm = 1
    sc.handoff_threshold = 0.6
    words = ["날씨", "메모장", "검색", "음악", "시간", "계산기", "브라우저", "파일"]
    intents = ["search_web", "act", "search_web", "act", "chat", "act", "browse", "act"]
    for i in range(400):
        w = words[i % len(words)]
        append(cfg.data_dir, "teacher", {"mode": "understand", "text": f"{w} {i}", "content": "", "context": "",
                                         "out": {"intent": intents[i % len(words)]}})
    j = Jarvis(cfg, register_parts=True)
    rec = j.train_selflm()
    print(rec)
    assert rec["val_after"] < rec["val_before"] * 0.5
    assert rec["scores"]["understand"] >= 0.6
    assert "understand" in rec["owned"]  # 넘겨받음
    out = j.router.student.call(mode="understand", text="계산기 999")
    print("자체 모델 답:", out)
    assert out["intent"] == "act"
    assert "자체 모델 크기" in j.selflm_report()
    j.close()


def test_growth_triggers_after_plateau(cfg, tmp_path):
    from jarvis.selflm.trainer import SelfTrainer

    sc = cfg.selflm
    sc.plateau_sleeps, sc.tokens_per_param = 2, 0.0
    sc.use_gpu = False
    tr = SelfTrainer(cfg.data_dir, sc)
    tr.stats["history"] = [{"val_after": v} for v in (2.0, 1.0, 0.999, 1.0)]
    assert tr.should_grow()
    test = [("x", b"[x]\nabc", b"def")] * 4
    n0 = tr.model.n_params()
    desc = tr.maybe_grow(test, torch.device("cpu"))
    assert "층 쌓기" in desc and tr.model.n_params() > n0
    assert (cfg.data_dir / "selflm" / "before_grow_1.pt").exists()  # 커지기 직전 모델 보관


def test_training_stops_when_user_comes_back(cfg):
    from jarvis.selflm.trainer import SelfTrainer

    sc = cfg.selflm
    sc.min_examples, sc.sleep_minutes, sc.use_gpu = 20, 5, False
    for i in range(60):
        append(cfg.data_dir, "teacher", {"mode": "understand", "text": f"말 {i}", "content": "", "context": "",
                                         "out": {"intent": "chat"}})
    calls = {"n": 0}

    def user_back():
        calls["n"] += 1
        return calls["n"] >= 3  # 30걸음쯤에서 정결 님이 돌아옴

    tr = SelfTrainer(cfg.data_dir, sc)
    rec = tr.train_session(should_stop=user_back)
    assert rec["stopped_early"] and rec["steps"] == 30
    assert (cfg.data_dir / "selflm" / "current.pt").exists()  # 배운 만큼은 저장
    assert tr.stats["history"] == []  # 중간에 멈춘 수면은 커지기 판단에 안 씀


def test_training_keeps_best_and_buckets_lengths(tmp_path):
    """비슷한 길이끼리 묶고 매번 섞기, 중간 시험에서 가장 좋았던 상태를 남기기."""
    import random

    from jarvis.selflm.trainer import length_buckets

    items = [("m", b"x" * n, b"y") for n in range(1, 41)]
    out = length_buckets(items, 8, 512, random.Random(0))
    assert sorted(out) == sorted(items)
    groups = [out[i:i + 8] for i in range(0, 40, 8)]
    for g in groups:
        lens = [len(p) for _, p, _ in g]
        assert max(lens) - min(lens) <= 8  # 한 묶음 안 길이 차이가 작음
    out2 = length_buckets(items, 8, 512, random.Random(1))
    assert out2 != out  # 묶음 순서는 섞임
