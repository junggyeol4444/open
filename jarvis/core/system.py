"""PC 상태 보기와 간단한 조작 (윈도우).

- 상태: CPU·메모리·저장 공간·배터리(psutil), 그래픽카드 사용량·메모리·온도(nvidia-smi 가 있으면)
- 소리: 윈도우 가상 키 VK_VOLUME_UP(0xAF)·VK_VOLUME_DOWN(0xAE)·VK_VOLUME_MUTE(0xAD)를 누른다. 한 번에 2%씩.
- 음악·영상: VK_MEDIA_PLAY_PAUSE(0xB3), VK_MEDIA_NEXT_TRACK(0xB0), VK_MEDIA_PREV_TRACK(0xB1)
  (지금 재생 중인 프로그램이 받는다. 키 값은 마이크로소프트 Virtual-Key Codes 문서 기준)
- 화면 잠금: user32.LockWorkStation
- 프로그램 닫기: taskkill /IM (강제 /F 없이 = 창에 닫기 요청을 보냄, 저장 안 한 내용이 있으면 프로그램이 물어봄)
"""

from __future__ import annotations

import shutil
import subprocess
import sys

VK = {"volume_up": 0xAF, "volume_down": 0xAE, "mute": 0xAD,
      "media_play_pause": 0xB3, "media_next": 0xB0, "media_prev": 0xB1}
KEYEVENTF_KEYUP = 0x0002


def press_vk(code: int, times: int = 1) -> None:
    if sys.platform != "win32":
        raise OSError("윈도우에서만 할 수 있어요")
    import ctypes

    u = ctypes.windll.user32
    for _ in range(max(1, times)):
        u.keybd_event(code, 0, 0, 0)
        u.keybd_event(code, 0, KEYEVENTF_KEYUP, 0)


def lock_screen() -> None:
    if sys.platform != "win32":
        raise OSError("윈도우에서만 할 수 있어요")
    import ctypes

    if not ctypes.windll.user32.LockWorkStation():
        raise OSError("화면 잠금 실패")


def gpu_status(run=subprocess.run) -> list[dict]:
    exe = shutil.which("nvidia-smi")
    if not exe:
        return []
    r = run([exe, "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu",
             "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10)
    out = []
    for line in (r.stdout or "").strip().splitlines():
        p = [x.strip() for x in line.split(",")]
        if len(p) == 5:
            try:
                out.append({"name": p[0], "util": int(float(p[1])), "mem_used": int(float(p[2])),
                            "mem_total": int(float(p[3])), "temp": int(float(p[4]))})
            except ValueError:
                pass
    return out


def status_text(gpu=gpu_status) -> str:
    import psutil

    cpu = psutil.cpu_percent(interval=0.5)
    vm = psutil.virtual_memory()
    lines = [f"CPU {cpu:.0f}%", f"메모리 {vm.used / 2**30:.1f} / {vm.total / 2**30:.1f}GB ({vm.percent:.0f}%)"]
    root = "C:\\" if sys.platform == "win32" else "/"
    try:
        du = psutil.disk_usage(root)
        lines.append(f"저장 공간({root}) 남은 {du.free / 2**30:.0f}GB / {du.total / 2**30:.0f}GB")
    except Exception:
        pass
    try:
        b = psutil.sensors_battery()
        if b is not None:
            lines.append(f"배터리 {b.percent:.0f}%" + (" (충전 중)" if b.power_plugged else ""))
    except Exception:
        pass
    for g in gpu():
        lines.append(f"그래픽카드 {g['name']}: 사용 {g['util']}%, 메모리 {g['mem_used']}/{g['mem_total']}MB, {g['temp']}도")
    top = sorted(psutil.process_iter(["name", "memory_info"]), key=lambda p: -(p.info["memory_info"].rss if p.info.get("memory_info") else 0))[:3]
    names = [f"{p.info['name']} {p.info['memory_info'].rss / 2**20:.0f}MB" for p in top if p.info.get("memory_info")]
    if names:
        lines.append("메모리 많이 쓰는 프로그램: " + ", ".join(names))
    return "\n".join(lines)


def find_processes(target: str) -> list[str]:
    """'크롬' -> chrome.exe 처럼 실행 중인 프로그램 이름 찾기."""
    import psutil

    from jarvis.parts.control import resolve_app

    want = resolve_app(target).lower()
    want_base = want.rsplit("\\", 1)[-1]
    if not want_base.endswith(".exe"):
        want_base += ".exe"
    found = set()
    for p in psutil.process_iter(["name"]):
        n = (p.info.get("name") or "")
        nl = n.lower()
        if nl == want_base or (len(target) >= 2 and target.lower() in nl):
            found.add(n)
    return sorted(found)


def close_app(name: str, run=subprocess.run) -> str:
    if sys.platform != "win32":
        raise OSError("윈도우에서만 할 수 있어요")
    r = run(["taskkill", "/IM", name], capture_output=True, text=True, timeout=15)
    return (r.stdout or r.stderr or "").strip()
