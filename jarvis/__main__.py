"""실행: python -m jarvis  (또는 설치 후 jarvis)

  jarvis            글로 대화
  jarvis --voice    "자비스"라고 부르면 듣고 말로 대답 (음성 부품 필요)
  jarvis doctor     어떤 부품을 쓸 수 있는지 보기
  jarvis sleep      지금 기억 정리(수면) 한 번 실행
  jarvis models     한국어 호출어·음성 인식 모델 받기 (약 133MB)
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

HELP = """명령어
  /부품      쓸 수 있는 부품과 라이선스
  /한도      지금 자원 사용량과 한도
  /수면      지금 기억 정리
  /기억      장기 기억(사실) 보기
  /기술      저장된 기술 보기
  /기술저장 이름 설명   방금 실행한 코드를 기술로 저장
  /자체모델  자체 언어 모델 크기, 시험 손실, 일 종류별로 Qwen3 와 같은 비율, 맡은 일
  /예약      반복 예약 보기 (만들기: "매일 9시에 ~", "30분마다 ~ 알려줘")
  /예약취소 번호   반복 예약 끄기
  /되돌리기  방금 자비스가 고친 프로젝트 파일 되돌리기
  /계속      마우스를 움직여 멈춘 뒤 다시 이어서 하기
  /끝        끝내기"""


def _ask(q: str) -> bool:
    ans = input(f"\n자비스> {q} (예/아니오) ").strip()
    return ans in ("예", "네", "응", "y", "yes", "ㅇ")


def _notify(m: str) -> None:
    print(f"\n자비스(알림)> {m}")


def _print_parts(j: Jarvis) -> None:
    for d in j.doctor():
        mark = "O" if d["available"] else "X"
        print(f"  [{mark}] {d['kind']:<9} {d['name']:<26} 램 {d['ram_mb']}MB 그래픽 {d['vram_mb']}MB  {d['license']}")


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
            if line in ("/도움", "/help"):
                print(HELP)
            elif line in ("/부품", "/parts"):
                _print_parts(j)
            elif line in ("/한도", "/budget"):
                u = j.guard.measure()
                v = "잴 수 없음" if u.vram_mb is None else f"{u.vram_mb:.0f}MB"
                print(f"  램 {u.ram_mb:.0f}MB / {j.cfg.budget.ram_mb}MB, 그래픽 {v} / {j.guard.vram_limit}MB")
                print("  켜진 부품: " + (", ".join(p.name for p in j.registry.running()) or "없음"))
            elif line in ("/수면", "/sleep"):
                print("자비스> " + j.sleep_now().summary())
            elif line in ("/기억", "/memory"):
                for f in j.memory.facts(k=50):
                    print("  - " + f)
            elif line in ("/기술", "/skills"):
                for m in j.skills.all():
                    print(f"  - {m.name}: {m.description} (성공 {m.success}, 실패 {m.fail})")
            elif line.startswith("/기술저장"):
                parts = line.split(maxsplit=2)
                if len(parts) < 3:
                    print("  사용법: /기술저장 이름 설명")
                else:
                    print("자비스> " + j.save_last_code_as_skill(parts[1], parts[2]))
            elif line in ("/자체모델", "/selflm"):
                print(j.selflm_report())
            elif line in ("/예약", "/schedules"):
                from jarvis.mind.schedule import describe

                rows = j.memory.schedules()
                if not rows:
                    print("  반복 예약이 없어요.")
                for sid, kind, text, every, due in rows:
                    nxt = time.strftime("%m-%d %H:%M", time.localtime(due))
                    print(f"  {sid}. {describe(every)} {'알림' if kind == 'remind' else '할 일'}: {text} (다음 {nxt})")
            elif line.startswith("/예약취소"):
                parts = line.split()
                ok = len(parts) == 2 and parts[1].isdigit() and j.memory.stop_schedule(int(parts[1]))
                print("자비스> " + ("예약을 껐어요." if ok else "사용법: /예약취소 번호"))
            elif line in ("/되돌리기", "/undo"):
                print("자비스> " + j.undo_last_edit())
            elif line in ("/계속", "/resume"):
                j.gate.stopped = False
                print("자비스> 다시 이어서 할게요.")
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
    try:
        while True:
            if wake is not None:
                wake.wait(also=ptt.event)
            else:
                ptt.event.wait()
                ptt.event.clear()
            speak.call(text="네")
            text = hear.call(audio=record())
            if not text:
                continue
            print(f"나> {text}")
            reply = j.handle(text)
            print(f"자비스> {reply}")
            speak.call(text=reply[:300])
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
    ap.add_argument("command", nargs="?", default="chat", choices=["chat", "doctor", "sleep", "models"])
    ap.add_argument("--voice", action="store_true")
    ap.add_argument("--config")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING, format="%(levelname)s %(message)s")
    if sys.platform == "win32":
        _windows_setup()

    j = Jarvis(load_config(args.config), ask=_ask, notify=_notify)
    if args.command == "doctor":
        _print_parts(j)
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
