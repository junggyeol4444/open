"""바이트 단위 작은 트랜스포머 + 배운 걸 유지한 채 커지기.

글자를 UTF-8 바이트(0~255)로 읽는다. 그래서 한국어용 단어장을 따로 만들 필요가 없다.
특수 기호: PAD=256, BOS=257, SEP=258(질문과 답 사이), EOS=259.

구조: 앞에 정규화(RMSNorm)를 두는 디코더 트랜스포머, 위치는 RoPE(회전 위치 표현)라서
학습한 길이보다 긴 글도 넣을 수 있다.

커지기 (모두 "커지기 직전과 같은 답을 내도록" 새 부분을 넣는다 -> 배운 게 사라지지 않는다):
- add_layer : 층 쌓기. 바로 아래 층을 복사하되 출력 쪽 무게를 0으로 해서 처음엔 아무 일도 안 하는 층으로
              시작한다 (층 쌓기로 키우기: Du 외, NeurIPS 2024 / 같은 답 유지: Net2Net 의 생각).
- widen_mlp : MLP 숨은 칸 늘리기. 기존 칸을 복제하고 나가는 무게를 나눠 가져서 답이 그대로다 (Net2Net, Chen 외 2016).
- add_heads : 주의(attention) 머리 늘리기. 새 머리의 출력 무게를 0으로 시작한다.
- widen_model : 모델 너비(d_model) 늘리기. 새 칸은 0으로 시작하고, 정규화 크기를 보정해서 답이 그대로다.
"""

from __future__ import annotations

import math

import torch
import torch.nn as nn
import torch.nn.functional as F

PAD, BOS, SEP, EOS = 256, 257, 258, 259
VOCAB = 260


def default_config() -> dict:
    return {"d_model": 128, "n_layer": 2, "n_head": 4, "head_dim": 32, "d_mlp": 512, "max_len": 1024}


class RMSNorm(nn.Module):
    def __init__(self, d: int, eps: float = 1e-6) -> None:
        super().__init__()
        self.eps = eps
        self.weight = nn.Parameter(torch.ones(d))

    def forward(self, x):
        return x * torch.rsqrt(x.pow(2).mean(-1, keepdim=True) + self.eps) * self.weight


def rope(x: torch.Tensor, start: int = 0) -> torch.Tensor:
    """x: (B, H, T, Dh). 회전 위치 표현. start: 이 조각의 첫 위치 (이어 쓰기 때)."""
    T, Dh = x.shape[-2], x.shape[-1]
    half = Dh // 2
    freq = 1.0 / (10000 ** (torch.arange(half, device=x.device, dtype=torch.float32) / half))
    ang = torch.arange(start, start + T, device=x.device, dtype=torch.float32)[:, None] * freq[None, :]
    cos, sin = ang.cos().to(x.dtype), ang.sin().to(x.dtype)
    x1, x2 = x[..., :half], x[..., half:]
    return torch.cat([x1 * cos - x2 * sin, x1 * sin + x2 * cos], dim=-1)


class Attention(nn.Module):
    def __init__(self, d: int, n_head: int, head_dim: int) -> None:
        super().__init__()
        self.n_head, self.head_dim = n_head, head_dim
        self.q = nn.Linear(d, n_head * head_dim, bias=False)
        self.k = nn.Linear(d, n_head * head_dim, bias=False)
        self.v = nn.Linear(d, n_head * head_dim, bias=False)
        self.o = nn.Linear(n_head * head_dim, d, bias=False)

    def forward(self, x, cache: dict | None = None):
        """cache: 이어 쓰기용 저장소 {"k","v"} (만들 때만). 앞에서 계산한 k, v 를 다시 계산하지 않는다."""
        B, T, _ = x.shape
        sh = lambda t: t.reshape(B, T, self.n_head, self.head_dim).transpose(1, 2)  # noqa: E731
        q, k, v = sh(self.q(x)), sh(self.k(x)), sh(self.v(x))
        start = 0 if cache is None or "k" not in cache else cache["k"].shape[-2]
        q, k = rope(q, start), rope(k, start)
        if cache is not None:
            if "k" in cache:
                k = torch.cat([cache["k"], k], dim=-2)
                v = torch.cat([cache["v"], v], dim=-2)
            cache["k"], cache["v"] = k, v
        y = F.scaled_dot_product_attention(q, k, v, is_causal=(start == 0 and T > 1))
        return self.o(y.transpose(1, 2).reshape(B, T, self.n_head * self.head_dim))


class MLP(nn.Module):
    def __init__(self, d: int, d_mlp: int) -> None:
        super().__init__()
        self.fc1 = nn.Linear(d, d_mlp)
        self.fc2 = nn.Linear(d_mlp, d)

    def forward(self, x):
        return self.fc2(F.gelu(self.fc1(x)))


class Block(nn.Module):
    def __init__(self, cfg: dict) -> None:
        super().__init__()
        self.n1 = RMSNorm(cfg["d_model"])
        self.attn = Attention(cfg["d_model"], cfg["n_head"], cfg["head_dim"])
        self.n2 = RMSNorm(cfg["d_model"])
        self.mlp = MLP(cfg["d_model"], cfg["d_mlp"])

    def forward(self, x, cache: dict | None = None):
        x = x + self.attn(self.n1(x), cache)
        return x + self.mlp(self.n2(x))


class SelfLM(nn.Module):
    def __init__(self, cfg: dict | None = None) -> None:
        super().__init__()
        self.cfg = dict(cfg or default_config())
        d = self.cfg["d_model"]
        self.emb = nn.Embedding(VOCAB, d)
        self.blocks = nn.ModuleList([Block(self.cfg) for _ in range(self.cfg["n_layer"])])
        self.norm = RMSNorm(d)
        self.head = nn.Linear(d, VOCAB, bias=False)
        self.apply(self._init)

    @staticmethod
    def _init(m):
        if isinstance(m, nn.Linear):
            nn.init.normal_(m.weight, std=0.02)
            if m.bias is not None:
                nn.init.zeros_(m.bias)
        elif isinstance(m, nn.Embedding):
            nn.init.normal_(m.weight, std=0.02)

    def n_params(self) -> int:
        return sum(p.numel() for p in self.parameters())

    def forward(self, idx, targets=None, mask=None, caches: list | None = None):
        x = self.emb(idx)
        for i, b in enumerate(self.blocks):
            x = b(x, caches[i] if caches is not None else None)
        logits = self.head(self.norm(x))
        if targets is None:
            return logits, None
        loss = F.cross_entropy(logits.reshape(-1, VOCAB), targets.reshape(-1), reduction="none").view(targets.shape)
        if mask is None:
            mask = (targets != PAD).float()
        loss = (loss * mask).sum() / mask.sum().clamp(min=1)
        return logits, loss

    # --- 만들기 (글 이어 쓰기) -------------------------------------------------
    @torch.no_grad()
    def generate(self, prompt: bytes, max_new: int = 256, temperature: float = 0.0, stop=EOS) -> bytes:
        self.eval()
        dev = next(self.parameters()).device
        ids = [BOS] + list(prompt) + [SEP]
        ids = ids[-(self.cfg["max_len"] - max_new):] if len(ids) + max_new > self.cfg["max_len"] else ids
        out: list[int] = []
        caches = [{} for _ in self.blocks]  # 이어 쓰기 저장소: 글자 하나마다 앞 글 전체를 다시 계산하지 않음
        x = torch.tensor([ids], device=dev)
        for _ in range(max_new):
            logits, _ = self(x, caches=caches)
            logit = logits[0, -1, :256].clone()  # 답은 바이트만
            eos_logit = logits[0, -1, EOS]
            if eos_logit > logit.max():
                break
            if temperature > 0:
                nxt = int(torch.multinomial(F.softmax(logit / temperature, -1), 1))
            else:
                nxt = int(logit.argmax())
            out.append(nxt)
            x = torch.tensor([[nxt]], device=dev)
        return bytes(out)


# --- 커지기 (배운 걸 유지) ------------------------------------------------------
@torch.no_grad()
def add_layer(model: SelfLM) -> SelfLM:
    """맨 위에 층 하나를 더 쌓는다. 바로 아래 층을 복사하고 출력 무게(attn.o, mlp.fc2)는 0 -> 처음엔 그대로."""
    src = model.blocks[-1]
    new = Block(model.cfg).to(next(model.parameters()).device)
    new.load_state_dict(src.state_dict())
    new.attn.o.weight.zero_()
    new.mlp.fc2.weight.zero_()
    new.mlp.fc2.bias.zero_()
    model.blocks.append(new)
    model.cfg["n_layer"] += 1
    return model


@torch.no_grad()
def widen_mlp(model: SelfLM, new_d_mlp: int, seed: int = 0) -> SelfLM:
    """Net2Net 방식으로 MLP 숨은 칸을 늘린다 (기존 칸 복제, 나가는 무게를 복제 수로 나눔)."""
    g = torch.Generator().manual_seed(seed)
    old = model.cfg["d_mlp"]
    if new_d_mlp <= old:
        return model
    for b in model.blocks:
        fc1, fc2 = b.mlp.fc1, b.mlp.fc2
        pick = torch.cat([torch.arange(old), torch.randint(0, old, (new_d_mlp - old,), generator=g)])
        count = torch.bincount(pick, minlength=old).float()
        dev = fc1.weight.device
        pick, count = pick.to(dev), count.to(dev)
        nf1 = nn.Linear(fc1.in_features, new_d_mlp).to(dev)
        nf1.weight.copy_(fc1.weight[pick])
        nf1.bias.copy_(fc1.bias[pick])
        nf2 = nn.Linear(new_d_mlp, fc2.out_features).to(dev)
        nf2.weight.copy_(fc2.weight[:, pick] / count[pick][None, :])
        nf2.bias.copy_(fc2.bias)
        b.mlp.fc1, b.mlp.fc2 = nf1, nf2
    model.cfg["d_mlp"] = new_d_mlp
    return model


@torch.no_grad()
def add_heads(model: SelfLM, extra: int) -> SelfLM:
    """주의 머리를 extra 개 더한다. 새 머리의 q,k,v 는 작은 무작위, 출력 무게는 0."""
    H, Dh, d = model.cfg["n_head"], model.cfg["head_dim"], model.cfg["d_model"]
    for b in model.blocks:
        a = b.attn
        dev = a.q.weight.device
        for name in ("q", "k", "v"):
            old = getattr(a, name)
            new = nn.Linear(d, (H + extra) * Dh, bias=False).to(dev)
            nn.init.normal_(new.weight, std=0.02)
            new.weight[: H * Dh].copy_(old.weight)
            setattr(a, name, new)
        o = nn.Linear((H + extra) * Dh, d, bias=False).to(dev)
        o.weight.zero_()
        o.weight[:, : H * Dh].copy_(a.o.weight)
        a.o = o
        a.n_head = H + extra
    model.cfg["n_head"] = H + extra
    return model


@torch.no_grad()
def widen_model(model: SelfLM, new_d: int) -> SelfLM:
    """너비 늘리기. 새 칸은 0으로 시작하고, RMSNorm 무게를 sqrt(d/new_d) 로 보정해서 답이 그대로다."""
    d = model.cfg["d_model"]
    if new_d <= d:
        return model
    dev = model.emb.weight.device
    scale = math.sqrt(d / new_d)

    def grow_norm(n: RMSNorm) -> RMSNorm:
        m = RMSNorm(new_d).to(dev)
        m.weight.fill_(scale)  # 새 칸 무게 (새 칸 값은 0 이라 처음엔 영향 없음)
        m.weight[:d].copy_(n.weight * scale)
        return m

    def grow_in(lin: nn.Linear) -> nn.Linear:  # 입력 쪽이 d -> new_d
        m = nn.Linear(new_d, lin.out_features, bias=lin.bias is not None).to(dev)
        nn.init.normal_(m.weight, std=0.02)  # 새 입력 칸은 0을 받으므로 처음엔 영향 없음
        m.weight[:, :d].copy_(lin.weight)
        if lin.bias is not None:
            m.bias.copy_(lin.bias)
        return m

    def grow_out(lin: nn.Linear) -> nn.Linear:  # 출력 쪽이 d -> new_d (새 출력 칸은 0)
        m = nn.Linear(lin.in_features, new_d, bias=lin.bias is not None).to(dev)
        m.weight.zero_()
        m.weight[:d].copy_(lin.weight)
        if lin.bias is not None:
            m.bias.zero_()
            m.bias[:d].copy_(lin.bias)
        return m

    emb = nn.Embedding(VOCAB, new_d).to(dev)
    emb.weight.zero_()
    emb.weight[:, :d].copy_(model.emb.weight)
    model.emb = emb
    for b in model.blocks:
        b.n1, b.n2 = grow_norm(b.n1), grow_norm(b.n2)
        b.attn.q, b.attn.k, b.attn.v = grow_in(b.attn.q), grow_in(b.attn.k), grow_in(b.attn.v)
        b.attn.o = grow_out(b.attn.o)
        b.mlp.fc1 = grow_in(b.mlp.fc1)
        b.mlp.fc2 = grow_out(b.mlp.fc2)
    model.norm = grow_norm(model.norm)
    head = nn.Linear(new_d, VOCAB, bias=False).to(dev)
    head.weight.zero_()
    head.weight[:, :d].copy_(model.head.weight)
    model.head = head
    model.cfg["d_model"] = new_d
    return model


def grow_step(model: SelfLM, stage: int) -> tuple[SelfLM, str]:
    """커지는 순서를 돌아가며: 층 쌓기 -> MLP 넓히기 -> 머리 더하기+너비 넓히기."""
    c = model.cfg
    kind = stage % 3
    if kind == 0:
        return add_layer(model), f"층 쌓기 ({c['n_layer'] - 1} -> {c['n_layer']}층)"
    if kind == 1:
        old = c["d_mlp"]
        widen_mlp(model, int(old * 1.5) // 64 * 64)
        return model, f"MLP 넓히기 ({old} -> {c['d_mlp']})"
    old = c["d_model"]
    add_heads(model, 2)
    widen_model(model, old + 2 * c["head_dim"])
    return model, f"너비 넓히기 ({old} -> {c['d_model']}, 머리 {c['n_head']}개)"
