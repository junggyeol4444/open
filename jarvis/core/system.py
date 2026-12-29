"""PC 상태 보기와 간단한 조작 (윈도우).

- 상태: CPU·메모리·저장 공간·배터리(psutil), 그래픽카드 사용량·메모리·온도(nvidia-smi 가 있으면)
- 소리: 윈도우 가상 키 VK_VOLUME_UP(0xAF)·VK_VOLUME_DOWN(0xAE)·VK_VOLUME_MUTE(0xAD)를 누른다. 한 번에 2%씩.
- 음악·영상: VK_MEDIA_PLAY_PAUSE(0xB3), VK_MEDIA_NEXT_TRACK(0xB0), VK_MEDIA_PREV_TRACK(0xB1)
  (지금 재생 중인 프로그램이 받는다. 키 값은 마이크로소프트 Virtual-Key Codes 문서 기준)
- 화면 잠금: user32.LockWorkStation
- 프로그램 닫기: taskkill /IM (강제 /F 없이 = 창에 닫기 요청을 보냄, 저장 안 한 내용이 있으면 프로그램이 물어봄)
"""

from __future__ import annotations

import re
import shutil
import time
import subprocess
import sys

VK = {"volume_up": 0xAF, "volume_down": 0xAE, "mute": 0xAD,
      "media_play_pause": 0xB3, "media_next": 0xB0, "media_prev": 0xB1, "media_stop": 0xB2}   # 마이크로소프트 Virtual-Key Codes 표의 VK_MEDIA_STOP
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


_HOST = re.compile(r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}|\d{1,3}(?:\.\d{1,3}){3}")


def ping(host: str, count: int = 2, run=subprocess.run) -> str:
    """'google.com 핑': 윈도우 ping.exe(-n) / 그 밖은 ping(-c). 주소는 도메인·IPv4 꼴만 받고 셸을 안 거침 (명령 끼워 넣기 막음).
    ICMP 를 막아 둔 곳도 있어서 '응답 없음'이 꼭 꺼졌다는 뜻은 아니라고 같이 말함."""
    if not _HOST.fullmatch(host or "") or host.startswith("-"):
        return "주소를 못 알아들었어요. 'google.com 핑'이나 '8.8.8.8 핑'처럼 말씀해 주세요."
    if re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}", host) and any(int(x) > 255 for x in host.split(".")):
        return "그런 IP 주소는 없어요 (각 자리는 0~255)."
    args = ["ping", "-n" if sys.platform == "win32" else "-c", str(count), host]
    try:
        p = run(args, capture_output=True, text=True, errors="replace", timeout=15)
    except FileNotFoundError:
        return "이 PC에 ping 명령이 없어요."
    except subprocess.TimeoutExpired:
        return f"{host}: 15초 안에 답이 없어요."
    out = (p.stdout or "") + (p.stderr or "")
    times = [float(x) for x in re.findall(r"(?:time|시간)\s*[=<]\s*(\d+(?:\.\d+)?)\s*ms", out, re.I)]
    if p.returncode == 0 and times:
        return f"{host}: 응답 있어요 ({len(times)}/{count}번, 평균 {sum(times) / len(times):.0f}ms)."
    if p.returncode == 0:   # 윈도우 ping 은 '대상 호스트에 연결할 수 없습니다' 답에도 0 을 돌려줄 수 있음
        return f"{host}: 응답 시간을 못 읽었어요. 중간 공유기가 '닿을 수 없음'이라고 답한 것일 수 있어요."
    return f"{host}: 응답이 없어요. 꺼져 있거나 주소가 틀렸거나, 그쪽에서 ping(ICMP)을 막아 둔 것일 수 있어요."


def cpu_name() -> str:
    """CPU 이름. 윈도우는 레지스트리 HKLM\\HARDWARE\\DESCRIPTION\\System\\CentralProcessor\\0 의 ProcessorNameString 을 읽기만 함."""
    if sys.platform == "win32":
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
                return str(winreg.QueryValueEx(k, "ProcessorNameString")[0]).strip()
        except OSError:
            pass
    import platform

    if sys.platform.startswith("linux"):
        try:
            for line in open("/proc/cpuinfo", encoding="utf-8", errors="ignore"):
                if line.lower().startswith("model name"):
                    return line.split(":", 1)[1].strip()
        except OSError:
            pass
    return platform.processor() or platform.machine()


def specs_text(gpu=gpu_status) -> str:
    """'컴퓨터 사양 알려줘': CPU·코어·메모리·저장 공간·그래픽카드·운영체제 (지금 사용량이 아니라 갖춘 것)."""
    import platform

    import psutil

    lines = [f"CPU {cpu_name()} ({psutil.cpu_count(logical=False) or '?'}코어 {psutil.cpu_count() or '?'}스레드)",
             f"메모리 {psutil.virtual_memory().total / 2**30:.0f}GB"]
    root = "C:\\" if sys.platform == "win32" else "/"
    try:
        lines.append(f"저장 공간({root}) {psutil.disk_usage(root).total / 2**30:.0f}GB")
    except Exception:
        pass
    for g in gpu():
        lines.append(f"그래픽카드 {g['name']} ({g['mem_total']}MB)")
    lines.append(f"운영체제 {platform.system()} {platform.release()}")
    return "\n".join(lines)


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


def monitor_off() -> None:
    """모니터 끄기: 마이크로소프트 WM_SYSCOMMAND 문서 - SC_MONITORPOWER(0xF170), lParam 2 = 화면 끄기.
    마우스·키보드를 움직이면 다시 켜짐."""
    import ctypes

    ctypes.windll.user32.PostMessageW(0xFFFF, 0x0112, 0xF170, 2)   # HWND_BROADCAST, WM_SYSCOMMAND


def enable_shutdown_privilege() -> bool:
    """마이크로소프트 'How to Shut Down the System' 예제대로 이 프로세스의 SE_SHUTDOWN_NAME 권한 켜기.
    TOKEN_ADJUST_PRIVILEGES(0x20) | TOKEN_QUERY(0x8), SE_PRIVILEGE_ENABLED(0x2) — 값은 winnt.h 기준 (윈도우 CI 로 확인)."""
    import ctypes
    from ctypes import wintypes as w

    class LUID(ctypes.Structure):
        _fields_ = [("LowPart", w.DWORD), ("HighPart", w.LONG)]

    class LUID_AND_ATTRIBUTES(ctypes.Structure):
        _fields_ = [("Luid", LUID), ("Attributes", w.DWORD)]

    class TOKEN_PRIVILEGES(ctypes.Structure):
        _fields_ = [("PrivilegeCount", w.DWORD), ("Privileges", LUID_AND_ATTRIBUTES * 1)]

    adv, k32 = ctypes.WinDLL("advapi32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
    k32.GetCurrentProcess.restype = w.HANDLE
    # 핸들(-1 같은 가짜 핸들 포함)은 64비트라 argtypes 를 꼭 정해야 함 (안 정하면 int 로 넘기다 OverflowError, 윈도우 CI 에서 잡힘)
    adv.OpenProcessToken.argtypes = [w.HANDLE, w.DWORD, ctypes.POINTER(w.HANDLE)]
    adv.OpenProcessToken.restype = w.BOOL
    adv.LookupPrivilegeValueW.argtypes = [w.LPCWSTR, w.LPCWSTR, ctypes.POINTER(LUID)]
    adv.LookupPrivilegeValueW.restype = w.BOOL
    adv.AdjustTokenPrivileges.argtypes = [w.HANDLE, w.BOOL, ctypes.POINTER(TOKEN_PRIVILEGES), w.DWORD, ctypes.c_void_p, ctypes.c_void_p]
    adv.AdjustTokenPrivileges.restype = w.BOOL
    k32.CloseHandle.argtypes = [w.HANDLE]
    tok = w.HANDLE()
    if not adv.OpenProcessToken(k32.GetCurrentProcess(), 0x20 | 0x8, ctypes.byref(tok)):
        return False
    try:
        tp = TOKEN_PRIVILEGES()
        tp.PrivilegeCount = 1
        if not adv.LookupPrivilegeValueW(None, "SeShutdownPrivilege", ctypes.byref(tp.Privileges[0].Luid)):
            return False
        tp.Privileges[0].Attributes = 0x2
        ctypes.set_last_error(0)
        ok = adv.AdjustTokenPrivileges(tok, False, ctypes.byref(tp), 0, None, None)
        return bool(ok) and ctypes.get_last_error() == 0
    finally:
        k32.CloseHandle(tok)


def sleep_now() -> None:
    """절전 (SetSuspendState: bHibernate=FALSE 면 절전). 권한을 먼저 켬."""
    import ctypes

    if not enable_shutdown_privilege():
        raise RuntimeError("절전 권한(SE_SHUTDOWN_NAME)을 켜지 못했어요")
    if not ctypes.WinDLL("powrprof").SetSuspendState(False, False, False):
        raise RuntimeError("윈도우가 절전을 거절했어요")


def top_processes(by: str = "both", n: int = 5, sample: float = 0.5, procs=None) -> str:
    """램·CPU 많이 쓰는 프로그램. 같은 이름(크롬 탭 여러 개 등)은 합쳐서 셈. CPU 는 sample 초 동안 잰 값."""
    import psutil

    ps = list(procs) if procs is not None else list(psutil.process_iter(["name", "memory_info"]))
    if by in ("cpu", "both") and procs is None:
        for p in ps:
            try:
                p.cpu_percent(None)
            except Exception:
                pass
        time.sleep(sample)
    ram: dict[str, float] = {}
    cpu: dict[str, float] = {}
    for p in ps:
        try:
            name = (p.info.get("name") or "").removesuffix(".exe") or "?"
            if name.lower() in ("system idle process", "idle"):
                continue
            mi = p.info.get("memory_info")
            ram[name] = ram.get(name, 0) + (mi.rss / 2**20 if mi else 0)
            if by in ("cpu", "both"):
                cpu[name] = cpu.get(name, 0) + p.cpu_percent(None)
        except Exception:
            continue
    cores = psutil.cpu_count() or 1
    lines = []
    if by in ("ram", "both"):
        top = sorted(ram.items(), key=lambda kv: -kv[1])[:n]
        total = psutil.virtual_memory().total / 2**20
        lines.append("램 많이 쓰는 프로그램: " + ", ".join(
            f"{k} {v / 1024:.1f}GB({v / total * 100:.0f}%)" if v >= 1024 else f"{k} {v:.0f}MB" for k, v in top))
    if by in ("cpu", "both"):
        top = [kv for kv in sorted(cpu.items(), key=lambda kv: -kv[1]) if kv[1] > 0][:n]
        lines.append("CPU 많이 쓰는 프로그램: " + (", ".join(f"{k} {v / cores:.0f}%" for k, v in top) if top else "거의 없어요"))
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
        if nl == want_base or (len(target) >= 3 and target.isascii() and target.lower() in nl):   # 'co' 가 code·conhost 를 다 잡지 않게
            found.add(n)
    return sorted(found)


def close_app(name: str, run=subprocess.run) -> str:
    if sys.platform != "win32":
        raise OSError("윈도우에서만 할 수 있어요")
    r = run(["taskkill", "/IM", name], capture_output=True, text=True, timeout=15)
    return (r.stdout or r.stderr or "").strip()


def _endpoint():
    """기본 스피커의 IAudioEndpointVolume (pycaw). 없으면 None."""
    try:
        from pycaw.pycaw import AudioUtilities
    except Exception:
        return None
    sp = AudioUtilities.GetSpeakers()
    ev = getattr(sp, "EndpointVolume", None)   # 새 pycaw
    if ev is not None:
        return ev
    from ctypes import POINTER, cast

    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import IAudioEndpointVolume

    return cast(sp.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None), POINTER(IAudioEndpointVolume))


def set_volume(level: float):
    """0.0~1.0 으로 맞춤 (SetMasterVolumeLevelScalar). pycaw 가 없으면 None."""
    ev = _endpoint()
    if ev is None:
        return None
    ev.SetMasterVolumeLevelScalar(max(0.0, min(1.0, float(level))), None)
    return True


def get_volume():
    """(0.0~1.0, 음소거 여부). IAudioEndpointVolume::GetMasterVolumeLevelScalar·GetMute (Microsoft 문서). pycaw 가 없으면 None."""
    ev = _endpoint()
    if ev is None:
        return None
    return float(ev.GetMasterVolumeLevelScalar()), bool(ev.GetMute())


def set_mute(on: bool):
    ev = _endpoint()
    if ev is None:
        return None
    ev.SetMute(1 if on else 0, None)
    return True
