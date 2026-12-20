"""/ 로 시작하는 명령어 (글 창과 채팅 창이 같이 씀)."""

from __future__ import annotations

import time

HELP = """명령어
  /부품      쓸 수 있는 부품과 라이선스
  /한도      지금 자원 사용량과 한도
  /수면      지금 기억 정리 + 자체 모델 학습
  /기억      장기 기억(사실) 보기
  /기술      저장된 기술 보기 (보고 배운 매크로 포함)
  /기술저장 이름 설명   방금 실행한 코드를 기술로 저장
  /자체모델  자체 언어 모델 크기, 시험 손실, 일 종류별로 Qwen3 와 같은 비율, 맡은 일
  /보고배우기  정결 님 조작을 보고 배우기 켜기·끄기
  /예약      반복 예약 보기 (만들기: "매일 9시에 ~", "30분마다 ~ 알려줘")
  /예약취소 번호   반복 예약 끄기
  /되돌리기  방금 자비스가 고친 프로젝트 파일 되돌리기
  /계속      마우스를 잡아서 멈춘 뒤 다시 이어서 하기
  /끝        끝내기"""


def parts_text(j) -> str:
    lines = []
    for d in j.doctor():
        mark = "O" if d["available"] else "X"
        lines.append(f"  [{mark}] {d['kind']:<9} {d['name']:<26} 램 {d['ram_mb']}MB 그래픽 {d['vram_mb']}MB  {d['license']}")
    return "\n".join(lines)


def run_command(j, line: str) -> str | None:
    """명령어면 결과 글, 명령어가 아니면 None."""
    line = line.strip()
    if not line.startswith("/"):
        return None
    if line in ("/도움", "/help"):
        return HELP
    if line in ("/부품", "/parts"):
        return parts_text(j)
    if line in ("/한도", "/budget"):
        u = j.guard.measure()
        v = "잴 수 없음" if u.vram_mb is None else f"{u.vram_mb:.0f}MB"
        return (f"  램 {u.ram_mb:.0f}MB / {j.cfg.budget.ram_mb}MB, 그래픽 {v} / {j.guard.vram_limit}MB\n"
                "  켜진 부품: " + (", ".join(p.name for p in j.registry.running()) or "없음"))
    if line in ("/수면", "/sleep"):
        return j.sleep_now().summary()
    if line in ("/기억", "/memory"):
        return "\n".join("  - " + f for f in j.memory.facts(k=50)) or "  기억한 사실이 아직 없어요."
    if line in ("/기술", "/skills"):
        return "\n".join(f"  - {m.name}: {m.description} (성공 {m.success}, 실패 {m.fail})" for m in j.skills.all()) or "  기술이 아직 없어요."
    if line.startswith("/기술저장"):
        parts = line.split(maxsplit=2)
        return "  사용법: /기술저장 이름 설명" if len(parts) < 3 else j.save_last_code_as_skill(parts[1], parts[2])
    if line in ("/자체모델", "/selflm"):
        return j.selflm_report()
    if line in ("/보고배우기", "/watch"):
        if getattr(j, "watcher", None) is not None and j.watcher.on:
            j.stop_watching()
            return "보고 배우기를 껐어요."
        return ("이제 정결 님이 하시는 조작을 보고 배울게요. 비밀번호 칸, 로그인·은행·결제 창은 기록하지 않아요."
                if j.start_watching() else "보고 배우기를 켤 수 없어요 (pynput 필요).")
    if line in ("/예약", "/schedules"):
        from jarvis.mind.schedule import describe

        rows = j.memory.schedules()
        if not rows:
            return "  반복 예약이 없어요."
        return "\n".join(
            f"  {sid}. {describe(every)} {'알림' if kind == 'remind' else '할 일'}: {text} "
            f"(다음 {time.strftime('%m-%d %H:%M', time.localtime(due))})" for sid, kind, text, every, due in rows)
    if line.startswith("/예약취소"):
        parts = line.split()
        ok = len(parts) == 2 and parts[1].isdigit() and j.memory.stop_schedule(int(parts[1]))
        return "예약을 껐어요." if ok else "사용법: /예약취소 번호"
    if line in ("/되돌리기", "/undo"):
        return j.undo_last_edit()
    if line in ("/계속", "/resume"):
        j.gate.stopped = False
        return "다시 이어서 할게요."
    return "모르는 명령어예요. /도움 을 입력해 보세요."
