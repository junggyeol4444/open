"""잘 때 자체 모델 학습 + 스스로 커지기.

한 번 잘 때마다
1. 배움 재료 창고에서 예제를 만든다 (시험용 10%는 학습에 안 씀)
2. 정해진 시간(sleep_minutes) 안에서 학습한다. 그래픽카드가 있으면 수면 그래픽 메모리 한도 안에서 쓴다.
3. 시험 손실을 재서 기록한다 (stats.json)
4. 최근 몇 번 동안 시험 손실이 거의 안 줄었고, 지금 크기에 비해 충분히 많이 배웠으면 커진다.
   커지기 직전 모델은 따로 남기고(before_grow_N.pt), 커진 뒤에도 답이 같은지 확인한다.
"""

from __future__ import annotations

from jarvis.core.atomic import write_json
import copy
import json
import logging
import math
import time
from pathlib import Path

import torch

from jarvis.selflm.data import examples, split
from jarvis.selflm.model import BOS, EOS, PAD, SEP, SelfLM, default_config, grow_step

log = logging.getLogger(__name__)


def encode(p: bytes, a: bytes, max_len: int) -> tuple[list[int], list[int]]:
    ids = [BOS] + list(p) + [SEP] + list(a) + [EOS]
    mask = [0] * (len(p) + 2) + [1] * (len(a) + 1)
    if len(ids) > max_len:  # 너무 길면 질문 앞쪽을 자른다
        cut = len(ids) - max_len
        ids, mask = [BOS] + ids[1 + cut:], [0] + mask[1 + cut:]
    return ids, mask


def length_buckets(items: list, batch_size: int, max_len: int, rng) -> list:
    """비슷한 길이끼리 묶어서 채우기(PAD)를 줄이고(그래픽카드에서 빨라짐), 묶음 순서는 매번 섞는다."""
    order = sorted(items, key=lambda it: min(len(it[1]) + len(it[2]) + 3, max_len) + rng.random())
    groups = [order[i:i + batch_size] for i in range(0, len(order), batch_size)]
    rng.shuffle(groups)
    return [it for g in groups for it in g]


def batches(items: list, batch_size: int, max_len: int, device):
    for i in range(0, len(items), batch_size):
        chunk = [encode(p, a, max_len) for _, p, a in items[i:i + batch_size]]
        T = max(len(ids) for ids, _ in chunk)
        x = torch.full((len(chunk), T), PAD, dtype=torch.long)
        m = torch.zeros((len(chunk), T))
        for j, (ids, mask) in enumerate(chunk):
            x[j, :len(ids)] = torch.tensor(ids)
            m[j, :len(mask)] = torch.tensor(mask, dtype=torch.float)
        inp, tgt, msk = x[:, :-1], x[:, 1:], m[:, 1:]
        yield inp.to(device), tgt.to(device), msk.to(device)


class SelfTrainer:
    def __init__(self, data_dir: Path, scfg, vram_mb: int | None = None) -> None:
        self.dir = Path(data_dir) / "selflm"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.data_dir = Path(data_dir)
        self.scfg = scfg
        self.vram_mb = vram_mb
        self.stats = json.loads((self.dir / "stats.json").read_text(encoding="utf-8")) if (self.dir / "stats.json").exists() else {
            "history": [], "grow_stage": 0, "tokens_since_grow": 0, "tokens_total": 0, "growths": []}
        self.model = self.load()

    # --- 저장·불러오기 ------------------------------------------------------
    def load(self) -> SelfLM:
        p = self.dir / "current.pt"
        if p.exists():
            ck = torch.load(p, map_location="cpu", weights_only=False)
            m = SelfLM(ck["cfg"])
            m.load_state_dict(ck["state"])
            return m
        cfg = default_config()
        cfg.update(self.scfg.start or {})
        return SelfLM(cfg)

    def save(self) -> None:
        torch.save({"cfg": self.model.cfg, "state": self.model.state_dict()}, self.dir / "current.tmp")
        (self.dir / "current.tmp").replace(self.dir / "current.pt")
        write_json((self.dir / "stats.json"), self.stats, ensure_ascii=False, indent=1)

    def device(self) -> torch.device:
        if torch.cuda.is_available() and self.scfg.use_gpu:
            if self.vram_mb:
                total = torch.cuda.get_device_properties(0).total_memory / 2**20
                torch.cuda.set_per_process_memory_fraction(min(1.0, self.vram_mb / total))
            return torch.device("cuda")
        return torch.device("cpu")

    # --- 시험 ---------------------------------------------------------------
    @torch.no_grad()
    def evaluate(self, items: list, device, max_items: int = 400) -> float:
        self.model.eval()
        tot, n = 0.0, 0
        for inp, tgt, msk in batches(items[:max_items], self.scfg.batch_size, self.model.cfg["max_len"], device):
            _, loss = self.model(inp, tgt, msk)
            tot += float(loss) * len(inp)
            n += len(inp)
        return tot / max(n, 1)

    # --- 학습 ---------------------------------------------------------------
    def train_session(self, max_minutes: float | None = None, should_stop=None) -> dict:
        """should_stop(): True 면 (정결 님이 PC 를 다시 쓰시면) 그때까지 배운 걸 저장하고 바로 멈춘다."""
        items = list(examples(self.data_dir))
        if len(items) < self.scfg.min_examples:
            return {"skipped": f"재료가 아직 적어요 ({len(items)}/{self.scfg.min_examples}개)"}
        train, test = split(items)
        if not test:
            test = train[-max(1, len(train) // 10):]
        dev = self.device()
        self.model.to(dev)
        before = self.evaluate(test, dev)
        minutes = max_minutes if max_minutes is not None else self.scfg.sleep_minutes
        bs = self.scfg.gpu_batch_size if dev.type == "cuda" else self.scfg.batch_size
        try:
            steps, tokens, stopped, best = self._train_loop(train, test, dev, minutes, bs, before, should_stop)
        except torch.cuda.OutOfMemoryError:
            # 그래픽 메모리가 모자라면 한 번에 보는 수를 반씩 줄여서 다시 (게임 등 다른 프로그램이 쓰는 중일 수 있음)
            torch.cuda.empty_cache()
            while bs > 4:
                bs //= 2
                try:
                    steps, tokens, stopped, best = self._train_loop(train, test, dev, minutes, bs, before, should_stop)
                    break
                except torch.cuda.OutOfMemoryError:
                    torch.cuda.empty_cache()
            else:
                self.model.to("cpu")
                return {"skipped": "그래픽 메모리가 모자라서 이번엔 못 배웠어요"}
        if best is not None and not stopped and best[0] < self.evaluate(test, dev, max_items=200):
            self.model.load_state_dict(best[1])  # 마지막보다 중간이 나았으면 그 상태로 (외워 버리기 막기)
        after = self.evaluate(test, dev, max_items=64 if stopped else 400)
        rec = {"t": time.time(), "params": self.model.n_params(), "steps": steps, "tokens": tokens,
               "val_before": before, "val_after": after, "examples": len(items), "stopped_early": stopped}
        if not stopped:
            self.stats["history"].append(rec)  # 커지기 판단은 끝까지 학습한 수면만 본다
        self.stats["tokens_since_grow"] += tokens
        self.stats["tokens_total"] += tokens
        rec["grew"] = "" if stopped else self.maybe_grow(test, dev)  # 중간에 멈춘 수면은 커지기 판단에서 뺌
        self.model.to("cpu")
        if dev.type == "cuda":
            torch.cuda.empty_cache()
        self.save()
        return rec

    def _train_loop(self, train, test, dev, minutes, bs, before, should_stop):
        import random

        rng = random.Random(len(self.stats["history"]))
        opt = torch.optim.AdamW(self.model.parameters(), lr=self.scfg.lr, weight_decay=0.01)
        t0 = time.monotonic()
        end = t0 + 60 * minutes
        steps, tokens = 0, 0
        stopped = False
        use_bf16 = dev.type == "cuda" and torch.cuda.is_bf16_supported()
        best = (self.evaluate(test, dev, max_items=200), copy.deepcopy(self.model.state_dict()))
        warm = max(1, self.scfg.warmup_steps)
        while time.monotonic() < end:
            for inp, tgt, msk in batches(length_buckets(train, bs, self.model.cfg["max_len"], rng), bs, self.model.cfg["max_len"], dev):
                self.model.train()
                # 학습률: 처음엔 천천히 올리고, 정해진 시간의 끝으로 갈수록 코사인으로 내림
                frac = min(1.0, (time.monotonic() - t0) / max(1.0, end - t0))
                if self.scfg.max_steps:
                    frac = max(frac, steps / self.scfg.max_steps)
                lr = self.scfg.lr * min(1.0, (steps + 1) / warm) * (0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * frac)))
                for g in opt.param_groups:
                    g["lr"] = lr
                with torch.autocast(device_type=dev.type, dtype=torch.bfloat16, enabled=use_bf16):
                    _, loss = self.model(inp, tgt, msk)
                opt.zero_grad(set_to_none=True)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(self.model.parameters(), 1.0)
                opt.step()
                steps += 1
                tokens += int(msk.sum())
                if self.scfg.eval_every_steps and steps % self.scfg.eval_every_steps == 0:
                    v = self.evaluate(test, dev, max_items=200)
                    if v < best[0]:
                        best = (v, copy.deepcopy(self.model.state_dict()))
                if should_stop is not None and steps % 10 == 0 and should_stop():
                    stopped = True
                    break
                if time.monotonic() >= end or (self.scfg.max_steps and steps >= self.scfg.max_steps):
                    break
            if stopped or (self.scfg.max_steps and steps >= self.scfg.max_steps):
                break
        return steps, tokens, stopped, best

    def should_grow(self) -> bool:
        h = [r["val_after"] for r in self.stats["history"] if "val_after" in r]
        w = self.scfg.plateau_sleeps
        if len(h) < w + 1:
            return False
        recent_best = min(h[-w:])
        earlier_best = min(h[:-w])
        plateau = recent_best > earlier_best * (1 - self.scfg.plateau_gain)
        enough = self.stats["tokens_since_grow"] >= self.scfg.tokens_per_param * self.model.n_params()
        return plateau and enough

    def maybe_grow(self, test: list, dev) -> str:
        if not self.should_grow():
            return ""
        stage = self.stats["grow_stage"]
        before_state = copy.deepcopy(self.model).to("cpu")
        loss_before = self.evaluate(test, dev, max_items=64)
        grown, desc = grow_step(self.model, stage)
        if grown.n_params() > self.scfg.max_params:
            self.model = before_state.to(dev)
            return f"더 커지면 한도({self.scfg.max_params:,}개)를 넘어서 멈춤"
        loss_after = self.evaluate(test, dev, max_items=64)
        if not math.isfinite(loss_after) or abs(loss_after - loss_before) > 0.01 + 0.01 * loss_before:
            self.model = before_state.to(dev)  # 배운 게 바뀌었으면 되돌림
            return f"커지기 확인 실패 ({loss_before:.4f} -> {loss_after:.4f}), 되돌림"
        n = len(self.stats["growths"]) + 1
        torch.save({"cfg": before_state.cfg, "state": before_state.state_dict()}, self.dir / f"before_grow_{n}.pt")
        self.model = grown
        self.stats["grow_stage"] = stage + 1
        self.stats["tokens_since_grow"] = 0
        self.stats["growths"].append({"t": time.time(), "what": desc, "params": grown.n_params(),
                                      "loss_before": loss_before, "loss_after": loss_after})
        return desc
