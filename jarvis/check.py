"""PC 점검 (`jarvis 점검` 또는 `run.bat 점검`).

정결 님 PC 에서 실제 수치를 재고, 그에 맞게 설정을 맞춘다. 단계마다 먼저 묻는다.
1. 부품 상태
2. 부품별 실제 램·그래픽 메모리 (켜기 전후 차이) -> measured.json (자원 한도 계산에 씀)
3. 마이크: 조용할 때 소리 크기, 말할 때 소리 크기, 말소리 감지, 음성 인식 결과
4. 스피커: 자비스 목소리가 들리는지, 스피커 소리가 마이크로 얼마나 들어오는지(메아리)
   -> 말 끊기 기준값(barge_in_level)을 메아리보다 높게
5. 호출어: "자비스"라고 불러서 깨어나는지
6. 자체 모델 그래픽카드 시험: 크기별 학습 속도와 그래픽 메모리 -> 커질 수 있는 최대 크기(max_params)
결과는 tuned.toml(설정)과 measured.json(부품 사용량)에 저장한다. jarvis.toml 에 직접 쓴 값이 있으면 그게 우선이다.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np

from jarvis.config import save_tuned
from jarvis.core.part import Kind


def _yes(ask, q: str, auto: bool) -> bool:
    return True if auto else ask(q)


# --- 부품 실제 사용량 ---------------------------------------------------------------
def _warm(part) -> None:
    """부품을 한 번 실제로 써서 모델이 메모리에 올라오게 한다."""
    k = part.kind
    if k == Kind.LANGUAGE:
        part.call(mode="understand", text="안녕")
    elif k == Kind.HEAR:
        part.call(audio=np.zeros(16000, dtype=np.float32))
    elif k == Kind.EMBED:
        part.call(texts=["시험"])
    elif k == Kind.SELFLM:
        part.call(mode="chat", text="안녕")


def measure_parts(j, say=print, kinds=(Kind.LANGUAGE, Kind.HEAR, Kind.WAKE, Kind.EMBED, Kind.SEE, Kind.BROWSE, Kind.SELFLM)) -> dict:
    out = {}
    j.registry.stop_all()
    time.sleep(1.0)
    for p in j.registry.all():
        if p.kind not in kinds or not p.available() or p.name == "language-router":
            continue
        before = j.guard.measure()
        try:
            p.start()
            _warm(p)
            time.sleep(1.0)
        except Exception as e:
            say(f"  {p.name}: 켜기 실패 ({e})")
            p.stop()
            continue
        after = j.guard.measure()
        ram = max(0.0, after.ram_mb - before.ram_mb)
        vram = None if after.vram_mb is None or before.vram_mb is None else max(0.0, after.vram_mb - before.vram_mb)
        out[p.name] = {"ram_mb": int(ram + 50), "vram_mb": int(vram + 50) if vram is not None else p.needs.vram_mb}
        say(f"  {p.name}: 램 {ram:.0f}MB, 그래픽 {'잴 수 없음' if vram is None else f'{vram:.0f}MB'} "
            f"(전에 넣어 둔 예상: 램 {p.needs.ram_mb}MB, 그래픽 {p.needs.vram_mb}MB)")
        p.stop()
        time.sleep(1.0)
    return out


def apply_measured(j) -> None:
    """measured.json 의 실제 사용량을 부품 예상값 대신 쓴다."""
    from jarvis.core.part import Needs

    f = j.cfg.data_dir / "measured.json"
    if not f.exists():
        return
    data = json.loads(f.read_text(encoding="utf-8"))
    for p in j.registry.all():
        m = data.get(p.name)
        if m and not isinstance(type(p).__dict__.get("needs"), property):
            p.needs = Needs(ram_mb=int(m["ram_mb"]), vram_mb=int(m["vram_mb"]))


# --- 소리 ------------------------------------------------------------------------
def record(seconds: float, sr: int = 16000) -> np.ndarray:
    import sounddevice as sd

    a = sd.rec(int(seconds * sr), samplerate=sr, channels=1, dtype="float32")
    sd.wait()
    return a[:, 0]


def frame_levels(a: np.ndarray, n: int = 480) -> np.ndarray:
    from jarvis.parts.audio import rms

    return np.array([rms(a[i:i + n]) for i in range(0, len(a) - n, n)]) if len(a) > n else np.zeros(1)


def check_mic(j, ask, say) -> dict:
    import sounddevice as sd

    dev = sd.query_devices(kind="input")
    say(f"  마이크: {dev['name']}")
    say("  3초 동안 조용히 있어 주세요...")
    quiet = frame_levels(record(3))
    say("  이제 5초 동안 평소처럼 아무 말이나 해 주세요 (예: 자비스, 오늘 날씨 어때)...")
    speech_audio = record(5)
    speech = frame_levels(speech_audio)
    noise, talk = float(np.percentile(quiet, 90)), float(np.percentile(speech, 90))
    say(f"  조용할 때 소리 크기 {noise:.4f}, 말할 때 {talk:.4f} ({talk / max(noise, 1e-6):.1f}배)")
    res = {"mic": dev["name"], "noise": noise, "talk": talk}
    try:
        text = j.registry.get(Kind.HEAR).call(audio=speech_audio)
        say(f"  알아들은 말: {text!r}")
        res["heard"] = text
    except Exception as e:
        say(f"  음성 인식 부품을 못 써요: {e}")
    if talk < noise * 2:
        say("  말소리가 잡음과 잘 구분되지 않아요. 마이크 위치나 윈도우 소리 설정(입력 크기)을 확인해 주세요.")
    return res


def check_speaker_and_echo(j, ask, say) -> dict:
    import sounddevice as sd

    from jarvis.parts.speak import read_wav  # noqa: F401  (부품이 쓰는 함수와 같은 방식)

    speak = j.registry.get(Kind.SPEAK)
    res = {}
    say("  자비스가 말해 볼게요. 이 동안 조용히 있어 주세요 (스피커 소리가 마이크로 얼마나 들어오는지도 잽니다).")
    rec_holder = {}

    def rec():
        rec_holder["a"] = record(4)

    import threading

    t = threading.Thread(target=rec)
    t.start()
    time.sleep(0.2)
    old = j.cfg.parts.barge_in
    j.cfg.parts.barge_in = False
    try:
        speak.call(text="자비스 점검 중입니다. 제 목소리가 잘 들리시나요?")
    finally:
        j.cfg.parts.barge_in = old
    t.join()
    echo = float(np.percentile(frame_levels(rec_holder.get("a", np.zeros(1))), 90))
    res["echo"] = echo
    res["heard_by_user"] = ask("자비스 목소리가 들렸나요?")
    say(f"  스피커 소리가 마이크로 들어온 크기(메아리): {echo:.4f}")
    if not res["heard_by_user"]:
        say("  윈도우 소리 설정에서 출력 장치와 크기를 확인해 주세요. 한국어 음성이 없으면 "
            "설정 > 시간 및 언어 > 언어 및 지역 > 한국어 > 음성 팩을 설치해 주세요.")
    try:
        res["output"] = sd.query_devices(kind="output")["name"]
    except Exception:
        pass
    return res


def check_wake(j, ask, say, tries: int = 3) -> dict:
    try:
        wake = j.registry.get(Kind.WAKE)
    except Exception as e:
        say(f"  호출어 부품이 없어요: {e}")
        return {"wake": "없음"}
    word = " / ".join(j.cfg.parts.wake_words) if wake.name.startswith("sherpa") else "hey jarvis"
    import threading

    for i in range(tries):
        say(f"  {i + 1}번째: 10초 안에 \"{word}\"라고 불러 주세요...")
        ev = threading.Event()
        timer = threading.Timer(10.0, ev.set)  # 10초가 지나면 단축키를 누른 것처럼 깨워서 시간 초과로 봄
        timer.start()
        got = wake.wait(also=ev)
        timer.cancel()
        if got == "wake":
            say("  들었어요!")
            return {"wake": "성공", "tries": i + 1}
        say("  못 들었어요.")
    return {"wake": "실패"}


# --- 자체 모델 그래픽카드 시험 -------------------------------------------------------
def gpu_bench(j, say=print, seconds: float = 15.0) -> dict:
    """크기를 키워 가며 학습 속도와 그래픽 메모리를 잰다. 한도(수면 그래픽 메모리 80%) 안에서 가장 큰 크기를 고른다."""
    import torch

    from jarvis.selflm.model import SelfLM, default_config, grow_step

    if not torch.cuda.is_available():
        say("  그래픽카드(CUDA)를 쓸 수 없어서 CPU 로 잽니다. 그래픽카드 학습을 하려면 install.ps1 의 PyTorch(CUDA 판) 설치를 다시 해 주세요.")
        dev = torch.device("cpu")
    else:
        dev = torch.device("cuda")
        say(f"  그래픽카드: {torch.cuda.get_device_name(0)}, 전체 {torch.cuda.get_device_properties(0).total_memory / 2**30:.1f}GB")
    limit_mb = j.cfg.budget.sleep_vram_mb * 0.8
    sc = j.cfg.selflm
    model = SelfLM(default_config())
    results, best = [], None
    stage = 0
    while True:
        m = model.to(dev)
        opt = torch.optim.AdamW(m.parameters(), lr=1e-4)
        B, T = sc.batch_size, min(512, m.cfg["max_len"])
        x = torch.randint(0, 256, (B, T + 1), device=dev)
        if dev.type == "cuda":
            torch.cuda.reset_peak_memory_stats()
            torch.cuda.synchronize()
        use_bf16 = dev.type == "cuda" and torch.cuda.is_bf16_supported()
        steps, t0 = 0, time.perf_counter()
        try:
            while time.perf_counter() - t0 < (seconds if dev.type == "cuda" else seconds / 3):
                with torch.autocast(device_type=dev.type, dtype=torch.bfloat16, enabled=use_bf16):
                    _, loss = m(x[:, :-1], x[:, 1:])
                opt.zero_grad(set_to_none=True)
                loss.backward()
                opt.step()
                steps += 1
            if dev.type == "cuda":
                torch.cuda.synchronize()
        except torch.cuda.OutOfMemoryError:
            say(f"  {m.n_params():,}개: 그래픽 메모리 부족")
            break
        dt = time.perf_counter() - t0
        peak = torch.cuda.max_memory_allocated() / 2**20 if dev.type == "cuda" else 0.0
        r = {"params": m.n_params(), "tokens_per_s": int(steps * B * T / dt), "peak_vram_mb": int(peak)}
        results.append(r)
        say(f"  {r['params']:>12,}개 파라미터: 초당 {r['tokens_per_s']:,} 토큰, 그래픽 메모리 최대 {r['peak_vram_mb']:,}MB")
        if dev.type == "cuda" and peak > limit_mb:
            break
        best = r
        if dev.type != "cuda" and r["params"] > 5_000_000:
            break
        if r["params"] > sc.max_params * 4:
            break
        del opt
        model = m.to("cpu")
        for _ in range(3):  # 층·MLP·너비를 한 바퀴 키움
            model, _ = grow_step(model, stage)
            stage += 1
        if dev.type == "cuda":
            torch.cuda.empty_cache()
    if dev.type == "cuda":
        torch.cuda.empty_cache()
    return {"device": dev.type, "results": results, "best": best, "limit_mb": limit_mb}


# --- 전체 ----------------------------------------------------------------------
def run_check(j, ask, say=print, auto: bool = False) -> dict:
    """auto=True 면 묻지 않고 소리 없이 할 수 있는 것만 (자동 시험용)."""
    report: dict = {}
    tuned: dict = {}
    say("== 1. 부품 상태 ==")
    from jarvis.commands import parts_text

    say(parts_text(j))

    if _yes(ask, "부품마다 실제 램·그래픽 메모리를 재 볼까요? (부품을 하나씩 켰다 끕니다)", auto):
        say("== 2. 부품별 실제 사용량 ==")
        m = measure_parts(j, say)
        (j.cfg.data_dir / "measured.json").write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
        apply_measured(j)
        report["measured"] = m

    if not auto:
        try:
            import sounddevice  # noqa: F401

            has_sound = True
        except Exception:
            has_sound = False
        if has_sound and ask("마이크를 점검할까요? (8초 정도 걸려요)"):
            say("== 3. 마이크 ==")
            report["mic"] = check_mic(j, ask, say)
        if has_sound and ask("스피커와 메아리를 점검할까요?"):
            say("== 4. 스피커·메아리 ==")
            sp = check_speaker_and_echo(j, ask, say)
            report["speaker"] = sp
            noise = report.get("mic", {}).get("noise", 0.0)
            level = round(max(0.04, sp["echo"] * 2.0, noise * 3.0), 4)
            say(f"  말 끊기 기준값을 {level} 로 맞출게요 (메아리의 2배, 잡음의 3배 중 큰 값).")
            tuned.setdefault("parts", {})["barge_in_level"] = level
        if has_sound and ask("호출어를 점검할까요?"):
            say("== 5. 호출어 ==")
            report["wake"] = check_wake(j, ask, say)

    from jarvis.selflm import has_torch

    if has_torch() and _yes(ask, "자체 모델 그래픽카드 시험을 할까요? (1~3분, 그래픽카드를 많이 씁니다. 게임 중이면 아니오)", auto):
        say("== 6. 자체 모델 그래픽카드 시험 ==")
        g = gpu_bench(j, say, seconds=3.0 if auto else 15.0)
        report["gpu"] = g
        if g["device"] == "cuda" and g["best"]:
            mp = int(g["best"]["params"])
            say(f"  수면 그래픽 메모리 한도의 80%({g['limit_mb']:.0f}MB) 안에서 커질 수 있는 최대 크기를 {mp:,}개로 맞출게요.")
            tuned.setdefault("selflm", {})["max_params"] = mp

    if tuned and _yes(ask, "잰 값으로 설정을 저장할까요?", auto):
        path = save_tuned(j.cfg, tuned)
        say(f"설정을 저장했어요: {path}")
    (j.cfg.data_dir / "check_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str),
                                                       encoding="utf-8")
    say(f"점검 기록: {j.cfg.data_dir / 'check_report.json'}")
    return report
