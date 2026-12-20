import time

from jarvis.mind.episodic import EpisodicMemory
from jarvis.mind.knowledge import SlowKnowledge
from jarvis.mind.reward import RewardSystem
from jarvis.mind.skills import SkillLibrary
from jarvis.mind.sleep import sleep
from jarvis.mind.understand import rule_understand
from jarvis.mind.working_memory import WorkingMemory


def test_working_memory_keeps_few_slots():
    wm = WorkingMemory(3)
    for i in range(3):
        wm.push("focus", f"일{i}", priority=0.1 * i)
    out = wm.push("goal", "중요한 목표", priority=0.9)
    assert out is not None and out.text == "일0"
    assert len(wm.items) == 3 and wm.goal() == "중요한 목표"


def test_episodic_add_search_facts(tmp_path):
    m = EpisodicMemory(tmp_path / "m.sqlite")
    m.add("fact", "정결 님은 3080 Ti를 쓴다", meta={"fact": "정결 님은 3080 Ti를 쓴다"})
    m.add("user", "오늘 날씨 어때")
    hits = m.search("그래픽카드 3080 Ti", k=1)
    assert hits and "3080" in hits[0].context
    assert m.remember_fact("램은 10GB까지")
    assert not m.remember_fact("램은 10GB까지")  # 같은 사실 두 번 안 넣음
    assert m.facts("램 한도") == ["램은 10GB까지"]
    m.add_reminder(time.time() - 1, "물 마시기")
    assert m.due_reminders() and not m.due_reminders()


def test_knowledge_learns_simple_rule():
    k = SlowKnowledge(dim=256, hidden=16)
    data = [("날씨 알려줘", "search_web", 1.0), ("날씨 알려줘", "run_code", 0.0)] * 30
    before = k.evaluate(data)
    k.train(data, epochs=5)
    assert k.evaluate(data) < before
    assert k.predict("날씨 알려줘", "search_web") > k.predict("날씨 알려줘", "run_code")


def test_reward_and_curiosity():
    r = RewardSystem(curiosity_threshold=0.5)
    s = r.evaluate(predicted=0.9, actual=0.0, similar_seen=0)
    assert s.error > 0.8 and s.importance > 0.6
    for _ in range(3):
        r.note_topic("주식", 0.9)
    r.note_topic("날씨", 0.1)
    r.note_topic("날씨", 0.1)
    assert [t for t, _ in r.curiosity()] == ["주식"]


def test_sleep_replays_promotes_and_keeps_better_knowledge(tmp_path):
    m = EpisodicMemory(tmp_path / "m.sqlite")
    k = SlowKnowledge(dim=256, hidden=16)
    for i in range(40):
        m.add("action", f"날씨 알려줘 {i % 3}", "search_web", 0.5, 1.0, 0.5, 0.5)
        m.add("action", f"날씨 알려줘 {i % 3}", "run_code", 0.5, 0.0, 0.5, 0.5)
    m.add("fact", "생일은 5월", meta={"fact": "생일은 5월"}, importance=1.0)
    new_k, rep = sleep(m, k, None, replay=200, seed=1)
    assert rep.new > 0 and rep.accepted
    assert "생일은 5월" in rep.promoted_facts
    assert new_k.predict("날씨 알려줘 1", "search_web") > new_k.predict("날씨 알려줘 1", "run_code")
    assert m.unconsolidated(10) == []  # 다 정리됨
    # 두 번째 수면은 예전 기억을 섞음
    m.add("action", "날씨 알려줘 2", "search_web", 0.5, 1.0, 0.5, 0.5)
    _, rep2 = sleep(m, new_k, None, replay=200, seed=2)
    assert rep2.old > 0


def test_skills_save_match_run(tmp_path):
    lib = SkillLibrary(tmp_path / "skills", tmp_path)
    lib.save("더하기", "두 수 더하기 계산", "def run(a=0, b=0):\n    return a + b\n", ["더하기", "계산"])
    assert lib.match("두 수 더하기")[0][1].name == "더하기"
    r = lib.run("더하기", a=2, b=3)
    assert r.ok and r.output == 5
    assert lib.meta("더하기").success == 1
    lib.save("고장", "늘 실패", "def run():\n    raise RuntimeError('x')\n")
    for _ in range(5):
        assert not lib.run("고장").ok
    assert lib.prune() == ["고장"]


def test_rule_understand():
    assert rule_understand("이거 기억해 내 생일은 5월이야")["intent"] == "remember"
    assert rule_understand("파이썬 3.13 새 기능 검색해줘")["intent"] == "search_web"
    u = rule_understand("10분 뒤에 물 마시라고 알려줘")
    assert u["intent"] == "remind" and u["args"]["minutes"] == 10
    assert rule_understand("```python\nprint(1)\n```")["intent"] == "run_code"
    assert rule_understand("3번 눌러줘")["args"] == {"op": "click", "number": 3}
    assert rule_understand("잘했어")["feedback"] == 1
