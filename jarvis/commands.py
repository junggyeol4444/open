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
  /예약취소 번호   예약 끄기 ("30분 뒤에 ~" 한 번짜리도)
  /되돌리기  방금 자비스가 고친 프로젝트 파일 되돌리기
  /계속      마우스를 잡아서 멈춘 뒤 다시 이어서 하기
  /그만      화면 조작을 다음 걸음 전에 멈추기 (조작 중엔 "그만"만 쳐도 됨)
  /연결      연결한 메일·일정·스마트홈 목록 (추가는 연결.bat)
  /휴대폰    휴대폰에서 쓰는 주소 보기 (/휴대폰 켜기, /휴대폰 끄기) - 채팅 창에서
  /끝        끝내기

말로 하는 것 (예)
  메일·일정·집   "새 메일 있어?", "김팀장 메일 왔어?", "어제 보낸 메일 뭐야", "2번 메일 읽어줘", "안 읽은 메일 다 읽음 표시해줘", "2번 메일 첨부 파일 저장해줘", "내일 일정", "내일 3시 치과 일정 추가해줘", "내일 치과 일정 4시로 옮겨줘", "내일 빈 시간 언제야", "거실 불 꺼줘", "30분 뒤에 거실 불 꺼줘", "외출 모드 켜줘", "회의 30분 전에 알려줘", "내일 오후 비어 있어?", "거실 불 언제 켰어?", "내일 첫 일정 몇 시야", "오늘 일정 끝나는 시간 언제야", "스탠드 밝기 올려줘", "에어컨 온도 올려줘", "내일 일정 중에 회의만 보여줘", "이번 주 회의 몇 개야", "이번 달 일정 보여줘", "크리스마스에 일정 있어?", "이번 주말에 뭐 있어", "다음 치과 언제야", "집에 켜진 거 뭐야", "현관문 잠겼어?", "에어컨 꺼져 있으면 켜줘", "방금 한 거 되돌려줘", "메일 몇 개 왔어", "2번 메일 누가 보냈어", "2번 메일 요약해줘", "거실 불 10시에 꺼줘", "오늘 남은 일정", "다음 회의까지 얼마나 남았어", "어제 온 메일 보여줘", "2번 메일 첨부 파일 뭐야", "거실 불 50%로", "거실 불 빨간색으로"
  기억          "나에 대해 뭐 기억해?", "3번 기억 '내 생일은 3월 5일'로 고쳐줘", "고친 기억 보여줘", "생일 잊어줘", "잊은 기억 보여줘", "2번 기억 다시 살려줘", "아까 한 거 다시 해줘",
                "앞으로 대답은 짧게 해줘", "반말로 해줘", "말투 설정 보여줘", "방금 말한 거 기억해줘", "아까 멈춘 거 이어서 해줘", "화면에서 저장 단추 어디 있어?", "나 뭐 좋아해?", "다시 말해줘", "크롬 창 왼쪽 반으로", "이 창 최대화해줘", "알림 미뤄줘", "화면 밝기 낮춰줘", "너 뭐 할 수 있어?", "알림 뭐 있어", "내 생일 기억해?", "3번 두 번 눌러줘", "3번 오른쪽 클릭해줘", "2번 칸에 날씨라고 쓰고 엔터", "엔터 쳐줘", "뒤로 가기", "앞으로 거실 불을 큰 불이라고 부를게", "별명 뭐 있어", "이 창 닫아줘", "3번에 마우스 올려줘", "요즘 나 뭐 많이 시켰어", "오늘 나랑 무슨 얘기 했어", "돋보기 켜줘", "글자 크게 해줘", "열린 창 뭐 있어", "3번 글자 복사해줘", "방금 뭐 시켰지", "뭐 배웠어", "3번 칸에 뭐라고 써 있어", "3번 누르고 엔터", "2번 칸 비워줘", "조금만 내려줘", "내 차는 소나타야", "2번 확인 눌러줘", "지금 몇 시야", "알림 다 취소해줘"
  하루          "오늘 어때?", "오늘 하루 정리해줘", "이번 주 정리해줘", "오늘 내가 뭐 했어", "할 일 추가해줘: 장보기", "메모해줘: 장비 점검"
  시간          "5분 타이머", "내일 7시 알람", "25분 집중", "크리스마스까지 며칠", "설날은 언제야"
  계산·찾기      "3만의 10%", "10마일은 몇 킬로미터", "100달러는 몇 원", "날씨 어때", "뉴스 알려줘", "보고서 파일 찾아줘"
  PC            "컴퓨터 상태", "소리 줄여", "아이유 노래 틀어줘", "화면 번역해줘", "화면 글자 복사해줘", "다운로드 폴더 정리해줘",
                "D:\\녹화\\a.mp4 mp3로 바꿔줘", "게임 모드 켜줘", "구석 표시 꺼줘", "남자 목소리로 바꿔줘"
                "램 많이 먹는 거 뭐야", "다운로드 끝나면 알려줘", "방송용 창 배치 저장해줘", "방송용 창 배치로 돌려줘",
                "스팀에서 배그 켜줘", "스팀 게임 목록", "D 드라이브에서 큰 파일 찾아줘", "D:\\녹화에서 같은 파일 찾아줘",
                "D:\\녹화\\오늘 압축해줘", "D:\\받은\\자료.zip 풀어줘", "D:\\사진\\a.png 50% 줄여줘",
                "화면 30초 녹화해줘", "화면 녹화 그만", "모니터 꺼줘", "절전 모드 해줘",
                "복사 기록 켜줘", "아까 복사한 거 보여줘", "상용구 저장해줘: 인사 = 안녕하세요", "인사 문구 붙여넣어줘",
                "복사한 글 글자 수 세줘", "일본은 지금 몇 시야", "뉴욕 오후 3시는 한국 몇 시야",
                "원격 켜기 등록해줘: 방송용 PC = 00:11:22:33:44:55", "방송용 PC 켜줘"
  방송          "방송 준비해줘", "방송 채팅 보여줘", "오늘 후원 얼마야", "유튜브 채팅 받아줘 (주소)", "지금 하이라이트",
                "하이라이트 클립 만들어줘", "쇼츠 만들어줘", "방송 요약해줘", "시청자 질문에 답 만들어줘", "휴방 공지 초안 써줘",
                "녹화 폴더 용량 얼마나 돼", "방송 제목 오늘은 마크 탐험으로 바꿔줘", "방송 카테고리 마인크래프트로 바꿔줘",
                "채팅창에 '잠깐 쉴게요' 보내줘", "채팅 공지 올려줘: 오늘은 마크", "슬로우 모드 10초로 해줘",
                "채팅 3번 가려줘", "내 채널 팔로워 몇 명이야", "최근 팔로워 누구야", "구독자 몇 명이야",
                "유튜브 구독자 몇 명이야", "최근 영상 조회수 알려줘", "디스코드에 방송 시작 알림 보내줘", "자빅스 문제 보여줘", "자체 모델 얼마나 컸어?", "자빅스 심각한 문제 생기면 알려줘",
                "이번 주 방송 일정표 만들어줘", "주사위 굴려줘", "1부터 100 중에 뽑아줘",
                "벌칙, 노래, 춤 중에 골라줘", "OBS 장면 게임 화면으로 바꿔줘"
  마크          "마크 서버 접속자 누구야", "play.example.kr 마크 서버 상태", "마크 서버에 /time set day 보내줘", "마크 서버 로그 에러 보여줘", "마크 서버 에러 생기면 알려줘", "마크 서버 월드 백업해줘", "마크 백업 목록", "D:\\dev\\TowerCore 플러그인 빌드해서 서버에 올려줘", "플러그인 설정 점검해줘", "서버 플러그인 목록 보여줘",
                "D:\\dev\\TowerCore 백업해줘"
  묶음·감시      "방송 시작 루틴 만들어줘: ...", "방송 시작 루틴 실행해줘", "https://... 바뀌면 알려줘", "https://... QR 코드 만들어줘"
보내기·지우기·옮기기·명령 실행처럼 되돌리기 어렵거나 남에게 가는 일은 하기 전에 물어봐요."""


def parts_text(j) -> str:
    lines = []
    for d in j.doctor():
        mark = "O" if d["available"] else "X"
        lines.append(f"  [{mark}] {d['kind']:<9} {d['name']:<26} 램 {d['ram_mb']}MB 그래픽 {d['vram_mb']}MB  {d['license']}")
    return "\n".join(lines)


STOP_WORDS = ("그만", "멈춰", "스톱", "중지", "그만해", "멈춰줘", "그만해줘", "/그만", "/멈춰")


def run_command(j, line: str) -> str | None:
    """명령어면 결과 글, 명령어가 아니면 None."""
    line = line.strip()
    if line.rstrip(".! ") in STOP_WORDS:
        ag = getattr(getattr(j, "thinker", None), "agent", None)
        if ag is not None and ag.running:   # 화면 조작 중이면 다음 걸음 전에 멈춤 (자비스가 바빠도 바로 받음)
            ag.cancel.set()
            return "멈출게요. 지금 하던 걸음까지만 하고 더 누르지 않아요."
        if line.startswith("/"):
            return "지금 하고 있는 화면 조작이 없어요."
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
    if line in ("/연결", "/connect"):
        from jarvis.connect.accounts import Accounts

        d = Accounts(j.cfg.data_dir).load()
        rows = [f"  {t}: " + (", ".join(a["id"] for a in d.get(k, [])) or "없음")
                for k, t in (("mail", "메일"), ("calendar", "일정"), ("home", "스마트홈"))]
        tg = (d.get("telegram") or {}).get("chat_id")
        rows.append("  텔레그램: " + ("연결됨" if tg else "없음"))
        return "연결한 것\n" + "\n".join(rows) + "\n추가·지우기: 연결.bat (jarvis 연결)"
    if line.startswith("/휴대폰"):
        return "휴대폰 주소는 채팅 창(run-app.bat)에서 '/휴대폰 켜기'로 열어요."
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
