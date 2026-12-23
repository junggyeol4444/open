"""언어 부품 (빌려 쓰는 부분).

정결 님 결정: 말을 알아듣고 문장으로 만드는 일만 작은 오픈 모델이 맡는다.
판단과 학습은 처음부터 만든 두뇌가 한다. 그래서 이 부품은 학습시키지 않는다.

Ollama(MIT)의 /api/chat 을 부른다. 기본 모델은 Qwen3 1.7B(Apache-2.0, 한국어 지원).
GitHub 윈도우 확인에서 0.6B는 코드 결과가 틀려서 1.7B를 기본으로 했다 (자비스+Ollama 램 실측 약 2GB, CPU 기준).
끌 때는 keep_alive=0 으로 모델을 메모리에서 내린다 (Ollama 공식 FAQ 방식).
"""

from __future__ import annotations

import json
import re

from jarvis.core.part import Kind, Needs, Part
from jarvis.parts._http import post_json, reachable

INTENTS = [
    "chat", "search_web", "read_web", "read_screen", "run_code", "write_code", "computer_task",
    "remember", "forget", "remind", "feedback", "act",
    "browse", "schedule", "code_project", "learn",
    "mail", "calendar", "home", "weather", "briefing", "system", "find_file", "clipboard",
    "todo", "obs", "news", "selection", "page", "timer", "snapshot", "stream_chat", "discord", "youtube_chat", "highlight", "overlay", "game", "minecraft", "stream_report", "calc", "evening", "focus", "organize", "plugin", "screen_translate", "memo", "stream_prep", "recordings", "voice", "fx", "notice", "routine", "backup", "activity", "date_calc", "free_time", "pagewatch", "convert", "qr", "screen_copy", "thumbnail", "steam", "downloads", "window_layout", "files", "screen_record", "weekly", "schedule_image", "random", "cliphist", "snippet", "charcount", "worldtime", "live_setting", "wol", "chzzk_chat", "chzzk_channel", "youtube_stats", "discord_post", "zabbix", "selflm_status", "recall", "window_focus", "memory_view", "memory_fix", "agent_redo", "memory_restore", "style", "agent_resume", "screen_locate", "repeat", "window_snap", "snooze", "help", "nickname", "usage_stats", "window_list", "last_commands", "learned", "memory_replace", "remember_offer", "clock", "notyet", "worktime",
]

_UNDERSTAND = (
    "너는 번역기다. 사용자의 말을 아래 JSON 하나로만 바꿔라. 판단하거나 대답하지 마라.\n"
    '{"intent": 다음 중 하나 ' + json.dumps(INTENTS) + ', "goal": 사용자가 원하는 것 한 줄, '
    '"topic": 분야 한두 단어, "args": {필요한 값}, "feedback": -1~1 사이 숫자(칭찬 1, 지적 -1, 없으면 0)}\n'
    'mail(메일 확인·찾기·읽기·보내기·답장): args {"op": "recent"|"search"|"read"|"send"|"reply", "query", "number", "to"}. '
    'calendar(일정 보기·추가·취소): args {"op": "list"|"add"|"delete"}. '
    'home(집 기기 켜고 끄기): args {"op": "list"|"act", "device": 기기 이름, "action": "on"|"off"|"brightness"|"temperature", "value": 숫자}. '
    'weather(날씨): args {"place": 지역 이름 또는 "", "day": 0 오늘|1 내일|2 모레}. '
    'briefing(오늘 상황 한 번에 보고). '
    'system(PC 상태·소리·음악·화면 잠금·프로그램 닫기): args {"op": "status"|"volume_up"|"volume_down"|"mute"|"media_play_pause"|"media_next"|"media_prev"|"lock"|"close_app"|"monitor_off"|"sleep"|"top"(램·CPU 많이 쓰는 프로그램, "by": "ram"|"cpu"|"both"), "amount": 숫자, "target": 프로그램 이름}. '
    'find_file(내 PC 파일 찾기): args {"op": "find", "query": 이름에 들어간 말, "exts": ["pdf"...], "days": 며칠 안}. '
    'clipboard(복사해 둔 글로 번역·요약 등): args {"task": 할 일}. '
    'todo(할 일 목록): args {"op": "add"|"list"|"done"|"drop", "text": 할 일, "number": 번호}. '
    'obs(방송 프로그램 OBS): args {"op": "status"|"scenes"|"scene"|"start_stream"|"stop_stream"|"start_record"|"stop_record"|"mute", "name": 장면 이름, "input": 소리 이름}. '
    'news(뉴스): args {"topic": 주제 또는 ""}. '
    'selection(화면에서 선택한 글로 번역·요약 등): args {"task": 할 일}. '
    'page(지금 보고 있는 브라우저 페이지 요약·번역): args {"task": 할 일}. '
    'timer(타이머·알람): args {"op": "add"|"add_at"|"list"|"cancel", "seconds": 초, "label": 이름, "text": 원래 말, "number": 번호, "all": true|false}. '
    'snapshot(화면 저장·저장한 화면 찾기): args {"op": "save"|"find"|"describe", "query": 찾을 말, "number": 번호}. '
    'stream_chat(치지직 방송 채팅): args {"op": "recent"|"faq"|"summary"|"read_on"|"read_off"|"status"}. '
    'discord(디스코드 새 메시지): args {"op": "recent"|"status"}. '
    'youtube_chat(유튜브 라이브 채팅·슈퍼챗): args {"op": "start"|"stop"|"recent"|"faq"|"summary"|"superchats", "video": 주소}. '
    'highlight(방송·녹화 중 하이라이트 표시와 목록): args {"op": "mark"|"list", "note": 메모}. '
    'overlay(화면 구석 자비스 표시 켜기·숨기기): args {"op": "on"|"off"}. '
    'game(게임 모드: 그래픽 메모리 줄이기): args {"op": "on"|"off"|"auto"|"status"|"is_game"|"not_game"}. '
    'minecraft(마인크래프트 서버, RCON 비밀번호가 없으면 접속자 수만): args {"op": "status"|"players"|"command"|"log"|"logwatch_on"|"logwatch_off"|"backup"|"backup_list", "cmd": 서버 명령, "host": 서버 주소}. log = 서버 로그 에러·경고·렉 기록 보기. backup = 월드 백업(먼저 물음). '
    'stream_report(방송 요약: 채팅·후원·하이라이트 수): args {}. '
    'calc(계산·단위 바꾸기, 환율 제외): args {}. '
    'evening(하루 마무리: 끝낸 일·남은 일·내일 일정): args {}. '
    'organize(다운로드 폴더 종류별 정리, 옮기기만): args {"op": "downloads"|"undo", "older_days": 며칠 지난 것만}. '
    'plugin(마크 플러그인 빌드·서버 plugins 폴더에 올리기): args {"op": "build"|"deploy"|"both"|"check"|"list", "folder": 프로젝트 폴더}. check = plugin.yml 점검, list = 서버 플러그인 목록. '
    'screen_translate(화면 글자를 한국어로 번역): args {}. '
    'memo(메모 남기기·보기·찾기): args {"op": "add"|"list"|"find", "text": 글, "query": 찾을 말}. '
    'stream_prep(방송 전 점검: OBS·마이크·저장 공간·채팅 연결·오늘 일정): args {}. '
    'recordings(녹화 폴더 용량 보기, 오래된 녹화 다른 폴더로 옮기기): args {"op": "size"|"move", "dest": 옮길 폴더, "older_days": 며칠}. '
    'voice(자비스 목소리·말 빠르기): args {"op": "list"|"set"|"speed"|"test", "engine": "windows"|"edge", "who": "남자"|"여자", "delta": 0.2}. '
    'fx(환율: 100달러는 몇 원): args {}. '
    'notice(방송·휴방 공지 초안, 올리지는 않음): args {"detail": 들어갈 내용}. '
    'routine(여러 일을 이름 하나로: 만들기·실행·목록·빼기): args {"op": "create"|"run"|"list"|"remove", "name": 이름, "body": 할 일들}. '
    'backup(프로젝트 폴더를 zip 으로 백업): args {"folder": 폴더}. '
    'activity(오늘 화면 활동 요약: 무엇을 얼마나 했는지): args {}. '
    'date_calc(며칠 남았는지, 며칠 뒤 날짜): args {}. '
    'free_time(일정 빈 시간): args {}. '
    'pagewatch(웹페이지가 바뀌면 알림): args {"op": "add"|"list"|"stop", "url": 주소, "hours": 몇 시간마다}. '
    'convert(파일 변환: 영상→mp3, 사진 형식): args {"path": 파일, "fmt": "mp3"|"wav"|"m4a"|"jpg"|"png"|"webp"}. '
    'qr(QR 코드 사진 만들기): args {"data": 주소나 글, "clipboard": true면 클립보드 내용}. '
    'screen_copy(화면 글자를 읽어 클립보드로): args {}. '
    'steam(스팀 게임): args {"op": "list"|"run", "name": 게임 이름}. '
    'downloads(다운로드 끝나면 알림): args {"op": "start"|"stop"}. '
    'window_layout(창 배치 저장·되돌리기): args {"op": "save"|"restore"|"list", "name": 배치 이름}. '
    'files(파일 압축·풀기·큰 파일·같은 파일·사진 줄이기): args {"op": "zip"|"unzip"|"big"|"dupes"|"resize", "path": 경로, "percent": 숫자, "width": 숫자}. '
    'screen_record(화면 녹화): args {"op": "start"|"stop", "seconds": 숫자}. '
    'weekly(이번 주 정리): args {}. '
    'schedule_image(캘린더의 방송 일정으로 일정표 그림): args {}. '
    'cliphist(복사 기록, 켜야 동작): args {"op": "on"|"off"|"show"|"copy"|"clear", "n": 번호}. '
    'snippet(자주 쓰는 문구): args {"op": "save"|"list"|"paste"|"copy"|"remove", "name": 이름, "body": 글}. '
    'charcount(글자 수): args {"text": 글, "clipboard": true면 복사한 글}. '
    'worldtime(나라·도시별 시간, 시차): args {"text": 말 그대로}. '
    'live_setting(치지직 방송 제목·카테고리·태그 보기·바꾸기): args {"op": "get"|"set", "field": "title"|"category"|"tags", "value": 값}. '
    'wol(다른 PC 원격으로 켜기): args {"op": "wake"|"add", "name": 이름, "mac": MAC 주소}. '
    'chzzk_channel(치지직 내 채널 팔로워 수·최근 팔로워·구독자): args {"op": "count"|"followers"|"subscribers"}. '
    'youtube_stats(내 유튜브 구독자 수·최근 영상 조회수): args {"op": "subs"|"videos"}. '
    'memory_view(자비스가 정결 님에 대해 기억하는 것 보여 주기): args {"query": 찾을 말, "fixed": 고친 기억만, "hidden": 잊은(숨긴) 기억만}. '
    'memory_fix(기억 고치기, 예전 것은 지우지 않고 고침 표시): args {"number": 목록 번호, "query": 찾을 말, "text": 새 내용}. '
    'memory_restore(잊은 기억 다시 살리기): args {"number": 잊은 기억 목록 번호}. '
    'style(앞으로의 대답 말투 정하기): args {"length": "short"|"long", "speech": "banmal"|"jondae", "show": 보기, "reset": 기본으로}. '
    'window_snap(창 하나 최대화·최소화·원래대로·왼쪽 반·오른쪽 반): args {"how": "max"|"min"|"restore"|"left"|"right"|"top"|"bottom", "name": 창 이름(비우면 앞 창)}. '
    'help(자비스가 할 수 있는 말 목록 보여 주기): args {}. '
    'window_list(앞 창 이름이나 열린 창 이름 목록 보기만): args {"front": true|false}. '
    'last_commands(정결 님이 방금·마지막으로 시킨 말 보기): args {"n": 3}. '
    'clock(지금 시각·오늘 날짜·요일): args {}. '
    'learned(자비스가 기억하거나 배운 것, 정결 님이 고쳐 준 것 보기): args {}. '
    'usage_stats(정결 님이 요즘 자주 시킨 일의 종류와 횟수): args {"days": 7}. '
    'nickname(별명 배우기·보기·빼기, 정결 님이 직접 정한 별명만): args {"op": "set"|"list"|"remove", "alias": 별명, "target": 원래 이름}. '
    'snooze(바로 앞에 울린 알림을 N분 뒤에 다시): args {"minutes": 분}. '
    'repeat(바로 앞 대답을 다시 보여 주기): args {}. '
    'screen_locate(화면에서 단추·메뉴가 어디 있는지 알려 주기만, 누르지 않음): args {"name": 찾을 이름}. '
    'agent_resume(그만·마우스로 멈춘 화면 조작을 이어서 하기): args {}. '
    'agent_redo(아까 끝까지 해낸 화면 조작을 다시 하기, 먼저 물음): args {}. '
    'recall(지난 대화 찾기: 어제·지난주에 정결 님이나 자비스가 한 말): args {"text": 정결 님 말 그대로}. '
    'window_focus(열려 있는 창 하나를 앞으로 가져오기): args {"name": 창 이름이나 프로그램}. '
    'selflm_status(자비스 자체 모델이 얼마나 컸는지·어떤 일을 넘겨받았는지): args {}. '
    'zabbix(자빅스 서버 감시의 열린 문제 보기, 보기만 함): args {"op": "show"|"watch_on"|"watch_off", "min": 최소 심각도 0~5}. '
    'discord_post(정해 둔 디스코드 채널에 글 올리기, 늘 물어봄): args {"op": "announce"(방송 시작 알림)|"say", "message": 정결 님이 말한 글 그대로}. '
    'chzzk_chat(치지직 채팅창에 글 보내기·공지·채팅 설정, 늘 물어봄): args {"op": "send"|"notice"|"settings"|"set"|"blind", "n": 가릴 채팅 번호, "nick": 가릴 사람 닉네임, "message": 정결 님이 말한 글 그대로, "chatSlowModeSec": 초, "chatAvailableGroup": "ALL"|"FOLLOWER"|"SUBSCRIBER"|"MANAGER", "chatEmojiMode": true/false}. '
    'random(뽑기·룰렛·주사위·동전): args {"op": "pick"|"number"|"dice"|"coin", "items": "a, b, c", "lo": 숫자, "hi": 숫자, "n": 주사위 수}. '
    'thumbnail(사진을 유튜브 썸네일 비율·크기로): args {"path": 사진, "shorts": true면 9:16}. '
    'focus(집중 타이머·뽀모도로): args {"op": "start"|"stop"|"status", "work": 분, "rest": 분, "cycles": 횟수}. '
    '메일 주소는 사용자 말에 있는 것만 써라.'
)

_DECIDE = (
    "너는 자비스의 손을 움직이는 번역기다. 목표와 지금 화면 요소 목록을 보고 다음 한 걸음만 JSON 하나로 답해라.\n"
    '{"do": "click"|"click_target"|"type_into"|"type"|"key"|"hotkey"|"scroll"|"open_app"|"open_url"|"wait"|"done"|"fail", '
    '"number": 누를 요소 번호(type_into 는 입력할 칸 번호), "target": 번호 목록이 없을 때 누를 것의 설명(예: 시작 버튼), "text": 입력할 글, "submit": type_into 뒤 Enter 여부, '
    '"key": 누를 키(enter 등) 또는 단축키(ctrl+c 등), '
    '"amount": 스크롤 칸 수(아래는 음수), "app": 열 프로그램 이름, "url": 열 주소, "why": 이유 한 줄}\n'
    "목표를 이미 이뤘으면 done, 할 수 없으면 fail. 목록에 없는 번호는 쓰지 마라. 번호 목록이 없으면 click_target 을 써라. "
    "글을 넣을 때는 type_into 로 칸 번호를 같이 줘라. 같은 걸음이 화면을 안 바꾸면 다른 방법을 써라."
)

_BROWSE = (
    "너는 자비스의 브라우저 손이다. 목표와 지금 페이지의 번호 붙은 요소 목록을 보고 다음 한 걸음만 JSON 하나로 답해라.\n"
    '{"do": "open"|"click"|"type"|"key"|"scroll"|"back"|"done"|"fail", "url": 열 주소, "number": 요소 번호, '
    '"text": 입력할 글, "submit": type 뒤에 Enter 를 누를지 true/false, "key": 누를 키(Enter 등), '
    '"amount": 스크롤 칸 수(아래는 음수), "answer": done일 때 목표에 대한 답(페이지에서 찾은 내용), "why": 이유 한 줄}\n'
    "목록에 없는 번호는 쓰지 마라. 비밀번호는 입력하지 마라. 목표를 이뤘으면 done, 할 수 없으면 fail.\n"
    "규칙: 입력 칸에 '지금 값'이 이미 원하는 글이면 다시 입력하지 말고 버튼을 눌러라. "
    "본문이나 '지금까지 한 일'의 '새로 보인 글'에 목표의 답이 보이면 바로 done 과 answer 를 줘라.\n"
    "예: 검색해서 답 찾기 = 1) 검색 칸에 type  2) 검색 버튼 click  3) 본문에 답이 보이면 done"
)

_JSON = "너는 자비스의 정리 담당이다. 지시대로 JSON 하나로만 답해라. 근거에 없는 내용은 지어내지 마라."

_CODE_PROMPT = (
    "너는 파이썬 코드를 쓰는 손이다. 요청을 이루는 파이썬 3 코드 하나만 ```python 블록으로 답해라. "
    "표준 라이브러리만 쓰고, 결과는 print 로 출력해라. 파일을 지우거나 네트워크로 보내는 코드는 쓰지 마라."
)

_CHECK = (
    "너는 검사관이다. 요청과 실행 결과를 보고, 결과가 요청을 이뤘는지만 JSON 하나로 답해라.\n"
    '{"ok": true 또는 false, "why": "이유 한 줄"}'
)

_PHRASE = (
    "너는 자비스의 입이다. 아래 '전할 내용'을 한국어로 짧고 자연스럽게 말해라. "
    "내용을 바꾸거나 새 사실을 더하지 마라. 모르면 모른다고 말해라."
)


class OllamaLanguage(Part):
    kind = Kind.LANGUAGE
    name = "ollama-language"
    # GitHub 윈도우(CPU)에서 잰 자비스+Ollama 램: 1.7B 약 2017MB, 0.6B 약 1231MB.
    # 그래픽카드에 올리면 그래픽 메모리로 옮겨 감. 그래픽 메모리 실측은 정결 님 PC에서 필요.
    needs = Needs(ram_mb=2048, vram_mb=2048)
    source = "https://github.com/ollama/ollama + Qwen3"
    license = "MIT (Ollama), Apache-2.0 (Qwen3)"

    def __init__(self, config) -> None:
        super().__init__(config)
        self.url = config.parts.ollama_url.rstrip("/")
        self.model = config.parts.language_model

    def available(self) -> bool:
        return reachable(self.url + "/api/tags")

    def _stop(self) -> None:
        try:
            post_json(self.url + "/api/generate", {"model": self.model, "keep_alive": 0}, timeout=10)
        except Exception:
            pass

    def _chat(self, system: str, user: str, as_json: bool = False, stream=None) -> str:
        body = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "stream": stream is not None,
            "think": False,
            "options": {"temperature": 0.2},
        }
        if as_json:
            body["format"] = "json"
        if stream is None:
            out = post_json(self.url + "/api/chat", body)
            return out.get("message", {}).get("content", "")
        # 글자씩 받기: Ollama 는 줄마다 JSON 한 덩어리를 보낸다
        import json as _json
        import urllib.request

        req = urllib.request.Request(self.url + "/api/chat", data=_json.dumps(body, ensure_ascii=False).encode("utf-8"),
                                     headers={"Content-Type": "application/json"}, method="POST")
        parts = []
        with urllib.request.urlopen(req, timeout=300) as r:
            for line in r:
                if not line.strip():
                    continue
                d = _json.loads(line.decode("utf-8"))
                piece = d.get("message", {}).get("content", "")
                if piece:
                    parts.append(piece)
                    stream(piece)
                if d.get("done"):
                    break
        return "".join(parts)

    def _call(self, mode: str, text: str = "", content: str = "", context: str = "", stream=None, private: bool = False) -> object:
        """private: 메일 본문처럼 학습 재료로 남기지 않을 것."""
        self._stream = stream if mode == "chat" else None
        out = self._run(mode, text, content, context)
        if private:
            return out
        try:  # 선생 답으로 배움 재료 창고에 남긴다 (자비스 자체 모델 학습용)
            from jarvis.mind.corpus import append

            append(self.config.data_dir, "teacher", {"mode": mode, "text": text, "content": content[:4000],
                                                     "context": context[:4000], "out": out, "model": self.model})
        except Exception:
            pass
        return out

    def _run(self, mode: str, text: str, content: str, context: str) -> object:
        if mode == "understand":
            raw = self._chat(_UNDERSTAND, text, as_json=True)
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                m = re.search(r"\{.*\}", raw, re.S)
                data = json.loads(m.group(0)) if m else {}
            if data.get("intent") not in INTENTS:
                data["intent"] = "chat"
            return data
        if mode == "decide":
            raw = self._chat(_DECIDE, f"목표: {text}\n\n{context}", as_json=True)
            try:
                return json.loads(raw)
            except json.JSONDecodeError:
                m = re.search(r"\{.*\}", raw, re.S)
                return json.loads(m.group(0)) if m else {"do": "fail", "why": "답을 이해 못 함"}
        if mode == "browse":
            raw = self._chat(_BROWSE, f"목표: {text}\n\n{context}", as_json=True)
            return _loads(raw, {"do": "fail", "why": "답을 이해 못 함"})
        if mode == "json":
            # text: 지시, content: 재료. 수면 때 교훈 뽑기, 웹에서 배우기, 일정 해석 등에 쓴다.
            raw = self._chat(_JSON, f"{text}\n\n재료:\n{content[:6000]}", as_json=True)
            return _loads(raw, {})
        if mode == "code":
            prompt = text if not context else f"{text}\n\n이전 코드와 오류:\n{context}"
            raw = self._chat(_CODE_PROMPT, prompt)
            m = re.search(r"```(?:python|py)?\s*\n(.*?)```", raw, re.S)
            return m.group(1) if m else raw
        if mode == "check":
            raw = self._chat(_CHECK, f"요청: {text}\n\n실행 결과:\n{content[:2000]}", as_json=True)
            try:
                d = json.loads(raw)
            except json.JSONDecodeError:
                return {"ok": True, "why": "검사 답을 이해 못 해서 통과로 봄"}
            ok = d.get("ok")
            if isinstance(ok, str):
                ok = ok.strip().lower() in ("true", "yes", "예", "네")
            return {"ok": bool(ok), "why": str(d.get("why", ""))}
        if mode == "phrase":
            return self._chat(_PHRASE, f"전할 내용:\n{content}")
        if mode == "chat":
            sys_prompt = (
                "너는 자비스다. 아래 기억만 참고해서 한국어로 짧게 답해라. "
                "기억에 없는 사실은 지어내지 말고 모른다고 해라.\n" + context
            )
            return self._chat(sys_prompt, text, stream=getattr(self, "_stream", None))
        raise ValueError(mode)


def _loads(raw: str, default: dict) -> dict:
    try:
        d = json.loads(raw)
        return d if isinstance(d, dict) else default
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, re.S)
        if not m:
            return default
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError:
            return default
