"""실행: python -m jarvis  (또는 설치 후 jarvis)

  jarvis            글로 대화
  jarvis --voice    "자비스"라고 부르면 듣고 말로 대답 (음성 부품 필요)
  jarvis doctor     어떤 부품을 쓸 수 있는지 보기
  jarvis sleep      지금 기억 정리(수면) 한 번 실행
  jarvis models     한국어 호출어·음성 인식 모델 받기 (약 133MB)
  jarvis app        채팅 창 열기 (글로 대화 + 음성 켜기 단추 + 보고 배우기)
  jarvis tray       알림 영역(시계 옆) 아이콘으로 뒤에서 켜 두기 (윈도우 시작 때 켜기도 여기서)
  jarvis autostart on|off   윈도우 시작할 때 알림 영역에 같이 켜기
  jarvis 점검       이 PC 에서 마이크·스피커·호출어·부품 사용량·그래픽카드 학습을 재고 설정 맞추기 (check)
  jarvis 연결       메일·일정·스마트홈·텔레그램 계정 추가와 시험 (connect)
"""

from __future__ import annotations

import argparse
import logging
import sys
import threading
import time

from jarvis.app import Jarvis
from jarvis.config import load_config
from jarvis.core.part import Kind

from jarvis.commands import HELP, parts_text, run_command  # noqa: E402


def _ask(q: str) -> bool:
    ans = input(f"\n자비스> {q} (예/아니오) ").strip()
    return ans in ("예", "네", "응", "y", "yes", "ㅇ")


def _notify(m: str) -> None:
    print(f"\n자비스(알림)> {m}")


def _print_parts(j: Jarvis) -> None:
    print(parts_text(j))


def _heartbeat(j: Jarvis, stop: threading.Event) -> None:
    interval = max(10.0, j.cfg.proactive.heartbeat_minutes * 60)
    while not stop.wait(interval):
        try:
            for m in j.tick():
                print(f"\n자비스> {m.text}\n나> ", end="", flush=True)
        except Exception as e:  # 먼저 말 걸기가 실패해도 대화는 계속
            logging.getLogger(__name__).warning("하트비트 실패: %s", e)


def text_loop(j: Jarvis) -> None:
    print("자비스예요. /도움 으로 명령어를 볼 수 있어요.")
    j.start_alarms(lambda t: print(f"\n자비스> {t}\n나> ", end="", flush=True))
    stop = threading.Event()
    threading.Thread(target=_heartbeat, args=(j, stop), daemon=True).start()
    try:
        while True:
            try:
                line = input("나> ").strip()
            except EOFError:
                break
            if not line:
                continue
            if line.startswith("```") and line.count("```") == 1:
                # 여러 줄 코드: 닫는 ``` 까지 읽는다
                buf = [line]
                while True:
                    try:
                        nxt = input("... ")
                    except EOFError:
                        break
                    buf.append(nxt)
                    if nxt.strip().startswith("```"):
                        break
                line = "\n".join(buf)
            if line in ("/끝", "/quit", "/exit"):
                break
            out = run_command(j, line)
            if out is not None:
                print(out)
            else:
                print("자비스> " + j.handle(line))
    finally:
        stop.set()
        j.close()


def voice_loop(j: Jarvis) -> None:
    from jarvis.parts.audio import PushToTalk, record_until_silence
    from jarvis.parts.sherpa import has_sherpa, models_ready, record_with_vad

    def record():
        if has_sherpa() and models_ready(j.cfg.data_dir):
            return record_with_vad(j.cfg.data_dir)  # Silero VAD 로 말 끝 찾기
        return record_until_silence()                # 없으면 소리 크기로

    hear, speak = j.registry.get(Kind.HEAR), j.registry.get(Kind.SPEAK)
    try:
        wake = j.registry.get(Kind.WAKE)
    except Exception:
        wake = None
    ptt = PushToTalk(j.cfg.parts.hotkey)
    has_hotkey = ptt.start()
    how = []
    if wake is not None:
        words = j.cfg.parts.wake_words if wake.name.startswith("sherpa") else ["hey jarvis"]
        how.append(" / ".join(f'"{w}"' for w in words))
    if has_hotkey:
        how.append(j.cfg.parts.hotkey)
    if not how:
        print("호출어 부품도 단축키도 쓸 수 없어요. 글 모드로 바꿀게요.")
        return text_loop(j)
    print(" 또는 ".join(how) + " 로 부르면 들을게요. 끝내려면 Ctrl+C.")
    from jarvis.voice import VoiceSession

    vs = VoiceSession(j, on_event=lambda kind, text: print(f"나> {text}"))

    def alert(t: str) -> None:
        print(f"자비스> {t}")
        try:
            speak.call(text=t.lstrip("⏰ "))
        except Exception:
            pass

    j.start_alarms(alert)
    try:
        while True:
            t = vs.once(hotkey_event=ptt.event)
            if t.reply:
                print(f"자비스> {t.reply}")
            for m in j.tick():
                print(f"자비스> {m.text}")
                speak.call(text=m.text)
    except KeyboardInterrupt:
        pass
    finally:
        ptt.stop()
        j.close()


def _windows_setup() -> None:
    """윈도우: 화면 배율(DPI) 때문에 클릭 위치가 어긋나지 않게, 한글 출력이 깨지지 않게."""
    import ctypes

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # 모니터별 DPI 인식
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
    for stream in (sys.stdout, sys.stderr, sys.stdin):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="jarvis")
    ap.add_argument("command", nargs="?", default="chat", choices=["chat", "doctor", "sleep", "models", "app", "tray", "autostart", "check", "점검", "connect", "연결"])
    ap.add_argument("--voice", action="store_true")
    ap.add_argument("--no-window", action="store_true", help="app: 창을 띄우지 않고 서버만")
    ap.add_argument("value", nargs="?", default="", help="autostart: on 또는 off")
    ap.add_argument("--config")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING, format="%(levelname)s %(message)s")
    if sys.platform == "win32":
        _windows_setup()

    if args.command == "autostart":
        from jarvis.ui.tray import set_autostart

        print(set_autostart(args.value != "off"))
        return 0
    if args.command == "tray":
        from jarvis.ui.server import ChatApp
        from jarvis.ui.tray import run_tray

        cfg = load_config(args.config)
        run_tray(ChatApp(lambda ask, notify: Jarvis(cfg, ask=ask, notify=notify), port=cfg.parts.ui_port))
        return 0
    if args.command == "app":
        from jarvis.ui.server import ChatApp

        cfg = load_config(args.config)
        ChatApp(lambda ask, notify: Jarvis(cfg, ask=ask, notify=notify), port=cfg.parts.ui_port).serve(
            open_window=not args.no_window)
        return 0
    if args.command in ("connect", "연결"):
        from jarvis.connect.wizard import Wizard

        Wizard(load_config(args.config)).run()
        return 0
    j = Jarvis(load_config(args.config), ask=_ask, notify=_notify)
    if args.command == "doctor":
        _print_parts(j)
        j.close()
        return 0
    if args.command in ("check", "점검"):
        from jarvis.check import run_check

        run_check(j, ask=_ask, auto=args.value == "auto")
        j.close()
        return 0
    if args.command == "models":
        from jarvis.parts.sherpa import download_models

        print("한국어 음성 모델을 받을게요 (약 133MB).")
        print("받은 곳: " + str(download_models(j.cfg.data_dir)))
        j.close()
        return 0
    if args.command == "sleep":
        print(j.sleep_now().summary())
        j.close()
        return 0
    if args.voice:
        voice_loop(j)
    else:
        text_loop(j)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
