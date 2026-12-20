from jarvis.config import Budget, load_config
from jarvis.core.budget import BudgetGuard
from jarvis.core.part import Kind, Needs, Part, PartUnavailable
from jarvis.core.registry import OverBudget, Registry

import pytest


class FakePart(Part):
    kind = Kind.CODE

    def __init__(self, name, ram, vram=0, ok=True):
        super().__init__(None)
        self.name, self.needs, self.ok = name, Needs(ram, vram), ok

    def available(self):
        return self.ok

    def _call(self, **kw):
        return self.name


class FixedGuard(BudgetGuard):
    def measure(self):
        from jarvis.core.budget import Usage
        return Usage(ram_mb=0, vram_mb=0)


def test_registry_picks_available_and_evicts_lru():
    reg = Registry(FixedGuard(Budget(ram_mb=1000, vram_mb=500)))
    a, b = FakePart("a", 600), FakePart("b", 600)
    b.kind = Kind.SEARCH
    reg.add(a)
    reg.add(b)
    assert reg.get(Kind.CODE).call() == "a"
    assert reg.get(Kind.SEARCH) is b      # a를 꺼야 b가 들어감
    assert not a.running and b.running


def test_registry_over_budget_and_unavailable():
    reg = Registry(FixedGuard(Budget(ram_mb=100, vram_mb=0)))
    reg.add(FakePart("big", 500))
    with pytest.raises(OverBudget):
        reg.get(Kind.CODE)
    reg2 = Registry(FixedGuard(Budget()))
    reg2.add(FakePart("x", 1, ok=False))
    with pytest.raises(PartUnavailable):
        reg2.get(Kind.CODE)


def test_config_toml(tmp_path):
    p = tmp_path / "jarvis.toml"
    p.write_text('[budget]\nram_mb = 4096\n[parts]\nsearxng_url = "http://localhost:8080"\n', encoding="utf-8")
    c = load_config(p)
    assert c.budget.ram_mb == 4096 and c.budget.vram_mb == 6144
    assert c.parts.searxng_url == "http://localhost:8080"
