"""설정. jarvis.toml 이 있으면 덮어쓴다.

기본값은 정결 님이 정한 자원 한도(2026-12-20)를 따른다.
- 평소 램: 10GB
- 게임과 같이 쓸 때 그래픽 메모리: 절반(약 6GB)
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field, fields, is_dataclass
from pathlib import Path


@dataclass
class Budget:
    ram_mb: int = 10_240          # 자비스 전체가 평소에 쓸 램 한도
    vram_mb: int = 6_144          # 평소(게임 중 포함) 그래픽 메모리 한도
    sleep_vram_mb: int = 10_240   # 수면(학습) 때 그래픽 메모리 한도. PC를 안 쓸 때만.
    check_seconds: float = 5.0    # 사용량 확인 주기
    game_margin_mb: int = 1_024   # 게임 중: 게임이 쓰는 그래픽 메모리 + 이만큼은 비워 둠 (게임마다 다르게 줄어듦)


@dataclass
class MindConfig:
    working_slots: int = 5            # 작업 기억 칸 수 (사람 기준 3~5덩어리)
    replay_per_sleep: int = 512       # 수면 한 번에 다시 볼 기억 수
    old_mix_ratio: float = 0.5        # 수면 때 예전 기억을 섞는 비율 (덮어쓰기 방지)
    curiosity_threshold: float = 0.5  # 이 이상 자주 틀리는 분야는 호기심 목록에
    knowledge_dim: int = 2048         # 느린 지식 입력 크기 (해시 특징 수)
    knowledge_hidden: int = 64        # 느린 지식 숨은 층 크기
    learn_by_itself: bool = True      # 쉬는 동안 스스로 인터넷을 보고 배우기
    learn_idle_minutes: float = 20.0  # 이만큼 안 쓰면 배우기 시작
    learn_pages_per_day: int = 30     # 하루에 읽을 웹 페이지 최대 수


@dataclass
class ProactiveConfig:
    heartbeat_minutes: float = 10.0   # 먼저 말 걸기·잠·배우기 검토 주기
    speak_threshold: float = 0.6      # 이 점수 이상일 때만 먼저 말함
    sleep_hour: int = -1              # -1: 정해진 시각 없이 안 쓸 때 아무 때나 (정결 님 결정 2026-12-20). 0~23 이면 그 시각에만
    idle_minutes_before_sleep: float = 60.0  # PC 를 이만큼 안 쓰시면 잠(정리+학습) 시작
    min_hours_between_sleeps: float = 3.0     # 잔 뒤 PC 를 다시 쓰시기 전에는 이 시간이 지나야 또 잠
    think_minutes: float = 30.0       # 스스로 생각하기(상황 모아서 먼저 말할 것 찾기) 주기
    think_per_day: int = 6            # 스스로 생각해서 먼저 말하는 횟수 하루 한도
    think_threshold: float = 0.6      # 이 점수 이상인 생각만 말함
    game_mode_auto: bool = True       # 게임을 하시면 알아서 게임 모드 (그래픽 메모리 줄이고 먼저 말하기 미룸)
    quiet_fullscreen: bool = True     # 전체 화면(게임·영상)일 때는 스스로 생각한 말은 미룸 (알림·일정은 그대로)
    pc_warn: bool = True              # 저장 공간 부족·메모리 가득·그래픽카드 뜨거움을 알림 (같은 것은 6시간에 한 번)
    disk_warn_gb: float = 10.0
    ram_warn_percent: float = 92.0
    gpu_warn_temp: int = 85
    evening_brief: bool = True        # 밤(evening_hour 시 이후)에 PC 를 쓰고 계시면 하루 마무리(끝낸 일·남은 일·내일 일정)를 한 번
    evening_hour: int = 22
    morning_brief: bool = True        # 아침(5~11시)에 PC 를 처음 쓰실 때 날씨·일정·메일을 먼저 한 번에 알려 줌


@dataclass
class PartsConfig:
    ollama_url: str = "http://127.0.0.1:11434"
    language_model: str = "qwen3:1.7b"     # 언어 부품 (학습시키지 않음). 0.6b는 윈도우 확인에서 코드 결과가 틀림
    vision_model: str = "qwen3-vl:2b"      # 화면 이해·화면 요소 위치 찾기
    embed_model: str = "qwen3-embedding:0.6b"  # 뜻으로 기억 찾기 (없으면 단어 검색만)
    embed_dims: int = 256                  # 벡터 칸 수 (모델 카드: 32~1024 가능)
    searxng_url: str = ""                  # 비어 있으면 SearXNG 대신 ddgs 로 검색
    search_region: str = "kr-kr"           # ddgs 검색 지역
    wiki_lang: str = "ko"                  # 마지막 대비 검색(위키백과) 언어
    stt_engine: str = "faster-whisper"     # faster-whisper | sherpa-onnx (한국어 전용, 가벼움)
    wake_engine: str = "korean"            # korean (sherpa-onnx, "자비스") | english (openWakeWord, "hey jarvis")
    wake_words: list = field(default_factory=lambda: ["자비스"])
    whisper_model: str = "small"
    tts_engine: str = "windows"            # windows | melo | edge  (edge 는 말할 글이 Microsoft 서버로 감, "목소리 바꿔줘"로 고름)
    tts_voice: str = ""                    # 목소리: 윈도우 목소리 이름 일부, 또는 Edge 목소리 (ko-KR-SunHiNeural 등)
    tts_speed: float = 1.0                 # 말 빠르기 (0.5~2.0)
    barge_in: bool = True                  # 말하는 중 사용자가 말하면 끊기
    barge_in_level: float = 0.06           # 끊는 소리 크기 기준 (스피커 소리에 잘못 끊기면 올리기)
    hotkey: str = "<ctrl>+<alt>+j"         # 호출어 대신 부르는 단축키
    follow_up_seconds: float = 6.0         # 대답한 뒤 이 시간 동안은 "자비스" 없이 이어서 말해도 들음 (0 이면 끔)
    follow_up_turns: int = 5               # 이어 듣기 최대 횟수
    browser_headless: bool = False         # False: 자비스 브라우저 창이 보임
    overlay: bool = True                   # 화면 구석 작은 자비스 표시 (윈도우)
    overlay_corner: str = "bottom-right"   # bottom-right / bottom-left / top-right / top-left
    schedule_font: str = ""              # 방송 일정표 그림 글꼴 파일 (비우면 맑은 고딕)
    clip_history: bool = False           # 복사 기록 (PC 램에만 20개, "복사 기록 켜줘"로도 켬)
    overlay_click_through: bool = True     # 마우스가 표시를 지나 뒤 창으로 (게임·방송 방해 안 함)
    ui_port: int = 0                       # 채팅 창 서버 포트 (0 이면 빈 포트 자동)
    ask_if_active_seconds: float = 30.0    # 이 시간 안에 마우스·키보드를 쓰셨으면 화면 조작 전에 물어봄
    watch_user: bool = True                # 정결 님 조작을 보고 배우기 (/보고배우기 로 켜고 끔)
    watch_exclude: list = field(default_factory=lambda: [
        "비밀번호", "password", "로그인", "login", "sign in", "은행", "bank", "결제", "payment", "카드", "card",
        "인증", "otp", "계좌", "증권", "kakaopay", "toss"])
    agent_max_steps: int = 15              # 화면 조작 한 번에 최대 몇 걸음
    code_max_tries: int = 3                # 코드 쓰고 고치기 최대 횟수
    screen_fps_while_talking: float = 1.0  # 대화 중 화면 확인 속도 (바뀐 화면만)
    screen_fps_idle: float = 0.2


@dataclass
class SelfLMConfig:
    """자비스 자체 언어 모델 (jarvis/selflm). PyTorch 가 있어야 학습한다."""
    enabled: bool = True
    use_gpu: bool = True               # 잘 때 그래픽카드로 학습 (수면 그래픽 메모리 한도 안에서)
    start: dict = field(default_factory=dict)  # 처음 크기 바꾸기 (비우면 d_model 128, 2층)
    batch_size: int = 16
    lr: float = 3e-4
    sleep_minutes: float = 30.0        # 한 번 잘 때 학습 시간
    max_steps: int = 0                 # 0 이면 시간만 봄 (시험용)
    min_examples: int = 200            # 재료가 이만큼 모이면 학습 시작
    plateau_sleeps: int = 3            # 최근 이만큼의 수면 동안
    plateau_gain: float = 0.02         # 시험 손실이 2% 넘게 안 줄면 "멈춤"으로 봄
    tokens_per_param: float = 20.0     # 지금 크기 x 이만큼 배운 뒤에만 커짐
    max_params: int = 150_000_000      # 이 이상은 안 커짐 (수면 그래픽 메모리 한도 고려한 시작값, 실측 뒤 조정)
    handoff_threshold: float = 0.9     # 일 종류별로 Qwen3 와 이만큼 같으면
    handoff_min: int = 50              # 시험 예제가 이만큼 이상일 때만
    handoff_confirm: int = 2           # 이만큼 연달아 넘으면 넘겨받음
    spot_check_every: int = 10         # 넘겨받은 뒤 몇 번에 한 번 Qwen3 와 비교
    stop_when_user_back: bool = True   # 학습 중 PC 를 다시 쓰시면 바로 멈춤 (게임 방해 안 하게)
    stop_if_active_seconds: float = 5.0
    study_minutes: float = 20.0        # 잘 때 학습 전에 선생(Qwen3)에게 배울 거리를 만들게 하는 시간
    study_per_day: int = 400           # 하루에 만드는 배울 거리 한도 (선생을 너무 오래 돌리지 않게)
    gpu_batch_size: int = 64           # 그래픽카드로 배울 때 한 번에 보는 예제 수 (메모리가 모자라면 반씩 줄여서 다시)
    warmup_steps: int = 50             # 학습률을 0에서 천천히 올리는 걸음 수, 그 뒤 코사인으로 내림
    eval_every_steps: int = 300        # 이만큼 배울 때마다 시험 손실을 재서 가장 좋았던 상태를 남김 (외워 버리기 막기)


@dataclass
class ConnectConfig:
    """메일·일정·스마트홈·휴대폰 연결 (계정은 `jarvis 연결` 로 추가, 비밀번호는 윈도우 자격 증명 관리자에)."""
    notify_new_mail: bool = True        # 새 메일이 오면 제목을 먼저 알려 줌 (하트비트마다 확인)
    remind_events_minutes: int = 15     # 일정 시작 몇 분 전에 알려 줄지 (0 이면 안 알림)
    my_name: str = "정결"                # 메일 초안에서 쓰는 사람 이름 (끝 인사 'OO 드림')
    learn_from_mail: bool = False       # 메일 본문을 자체 모델 학습 재료로 남길지 (인증 번호·개인 정보가 섞여서 기본은 안 남김)
    phone_lan: bool = False             # 휴대폰(같은 와이파이)에서 채팅 창 쓰기. 켜면 고정 포트로 집 안 네트워크에 엶
    phone_port: int = 8765
    phone_bind: str = "0.0.0.0"         # Tailscale 주소만 열려면 그 주소(100.x.x.x)를 넣기
    telegram: bool = True               # 텔레그램 봇을 연결해 두었으면 밖에서도 대화
    weather_place: str = "서울"          # 날씨 기본 지역 ("오늘 날씨 어때" 처럼 지역을 안 말했을 때)
    weather_lat: float = 0.0            # 위도·경도를 직접 넣으면 지역 이름 찾기를 건너뜀 (0 이면 이름으로 찾음)
    weather_lon: float = 0.0
    obs_url: str = "ws://127.0.0.1:4455"  # OBS 도구 > WebSocket 서버 설정의 주소 (비밀번호는 `jarvis 연결`에서, 자격 증명 관리자에 저장)
    discord_channels: list = field(default_factory=list)  # 새 메시지를 알릴 디스코드 채널 ID들 (봇 DM·정결 님 부르기는 늘 알림)
    discord_user_id: str = ""            # 정결 님 디스코드 사용자 ID (이 사람을 부른 메시지를 알림)
    discord_announce_channel: str = ""   # 방송 시작 알림을 올릴 디스코드 채널 ID (올리기 전에 늘 물어봄)
    discord_announce_text: str = "🔴 방송 시작! {title}"   # 알림 글 틀. {title} = 치지직 방송 제목, {links} = 아래 주소들
    stream_links: list = field(default_factory=list)       # 알림에 넣을 내 방송 주소 (정결 님이 직접 적은 것만)
    chzzk_read_aloud: bool = False       # 치지직 채팅을 소리 내어 읽기 ("채팅 읽어줘"로 켜고 "채팅 그만 읽어"로 끔)
    chzzk_read_donations: bool = False   # 치지직 후원을 소리 내어 읽기 ("후원 읽어줘"로 켬). 알림은 늘 띄움
    mc_host: str = "127.0.0.1"           # 마인크래프트 서버 RCON 주소 (비밀번호는 `연결.bat` 12번)
    mc_port: int = 25575                 # server.properties 의 rcon.port
    mc_game_port: int = 25565            # 접속 포트 (RCON 없이 켜져 있는지·접속자 수 볼 때)
    plugin_project: str = ""             # 마크 플러그인 프로젝트 폴더 (말로 폴더를 주면 그걸 기억해서 다음에 씀)
    mc_plugins_dir: str = ""             # 서버 plugins 폴더 (예: D:\\server\\plugins)
    mc_server_dir: str = ""              # 마크 서버 폴더 (logs\\latest.log 를 읽음). 비우면 plugins 폴더의 위 폴더
    mc_backup_dir: str = ""              # 마크 월드 백업 zip 을 둘 폴더 (비우면 자비스 폴더 안 mc_backups). 예전 백업은 지우지 않음
    zabbix_url: str = ""                 # 자빅스 프런트엔드 주소 (예: http://192.168.0.10/zabbix). API 토큰은 `연결.bat` 13번
    zabbix_alert_min: int = 4            # "자빅스 문제 생기면 알려줘"에서 알릴 심각도 (4 High, 5 Disaster)
    backup_dir: str = ""                 # 프로젝트 백업 zip 을 둘 폴더 (비우면 자비스 폴더 안 project_backups)
    record_archive_dir: str = ""         # 오래된 녹화를 옮길 폴더 (말로 폴더를 주면 그쪽)
    downloads_dir: str = ""              # "다운로드 끝나면 알려줘"에서 볼 폴더 (비우면 사용자 Downloads)
    mail_attach_dir: str = ""            # "2번 메일 첨부 파일 저장해줘"로 저장할 폴더 (비우면 Downloads 안 '자비스 메일 첨부')
    music_site: str = "youtube"          # "아이유 노래 틀어줘": youtube | youtube_music 검색 결과를 엶
    stream_auto: bool = True             # OBS 방송을 시작하면 치지직·유튜브 채팅·후원 받기를 켜고, 끝나면 유튜브는 끔(쿼터 아끼기)
    record_dir: str = ""                 # 녹화 폴더 (비우면 OBS 에 물어보고, OBS 가 꺼져 있으면 내 동영상 폴더)
    highlight_hotkey: str = "<ctrl>+<alt>+h"   # 이 키를 누르면 바로 하이라이트 표시 (게임 중에도, 말 안 해도). 비우면 끔
    clip_before: float = 30.0            # 하이라이트 클립: 표시한 때보다 몇 초 앞부터
    clip_after: float = 15.0             # 하이라이트 클립: 표시한 때부터 몇 초 뒤까지
    youtube_channel_id: str = ""         # 내 유튜브 채널 ID (UC...). 라이브 주소 없이 "유튜브 채팅 받아줘"라고 하면 지금 라이브를 찾음
    news_topics: list = field(default_factory=list)  # 아침 보고에 넣을 관심 뉴스 주제 (예: ["인공지능", "마인크래프트"]). 비우면 안 넣음


@dataclass
class Config:
    home: Path = field(default_factory=lambda: Path.home() / ".jarvis")
    budget: Budget = field(default_factory=Budget)
    mind: MindConfig = field(default_factory=MindConfig)
    proactive: ProactiveConfig = field(default_factory=ProactiveConfig)
    parts: PartsConfig = field(default_factory=PartsConfig)
    selflm: SelfLMConfig = field(default_factory=SelfLMConfig)
    connect: ConnectConfig = field(default_factory=ConnectConfig)

    @property
    def data_dir(self) -> Path:
        self.home.mkdir(parents=True, exist_ok=True)
        return self.home

    @property
    def sandbox_dir(self) -> Path:
        """1단계 권한(알리고 진행)으로 코드를 쓰고 실행하는 격리 폴더."""
        p = self.data_dir / "sandbox"
        p.mkdir(parents=True, exist_ok=True)
        return p


def _merge(obj, data: dict) -> None:
    for f in fields(obj):
        if f.name not in data:
            continue
        cur = getattr(obj, f.name)
        val = data[f.name]
        if is_dataclass(cur) and isinstance(val, dict):
            _merge(cur, val)
        elif isinstance(cur, Path):
            setattr(obj, f.name, Path(val).expanduser())
        else:
            setattr(obj, f.name, type(cur)(val) if cur is not None else val)


def load_config(path: str | Path | None = None) -> Config:
    """기본값 < 점검 결과(tuned.toml, `jarvis 점검`이 씀) < 정결 님 설정(jarvis.toml) 순서로 덮어쓴다."""
    cfg = Config()
    candidates = [Path(path)] if path else [Path("jarvis.toml"), cfg.home / "jarvis.toml"]
    user = next((p for p in candidates if p.is_file()), None)
    user_data = {}
    if user is not None:
        with user.open("rb") as fh:
            user_data = tomllib.load(fh)
        if "home" in user_data:
            cfg.home = Path(user_data["home"]).expanduser()
    tuned = cfg.home / "tuned.toml"
    if tuned.is_file():
        with tuned.open("rb") as fh:
            _merge(cfg, tomllib.load(fh))
    _merge(cfg, user_data)
    return cfg


def save_tuned(cfg: Config, values: dict) -> Path:
    """점검 결과를 tuned.toml 에 저장한다. values: {"parts": {"barge_in_level": 0.08}, ...}"""
    p = cfg.home / "tuned.toml"
    old: dict = {}
    if p.is_file():
        with p.open("rb") as fh:
            old = tomllib.load(fh)
    for sec, kv in values.items():
        old.setdefault(sec, {}).update(kv)

    def fmt(v):
        if isinstance(v, bool):
            return "true" if v else "false"
        if isinstance(v, (int, float)):
            return repr(v)
        if isinstance(v, list):
            return "[" + ", ".join(fmt(x) for x in v) + "]"
        return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'

    lines = ["# jarvis 점검이 잰 값으로 맞춘 설정. jarvis.toml 에 같은 값이 있으면 그쪽이 우선.", ""]
    for sec, kv in old.items():
        if not isinstance(kv, dict):
            continue
        lines.append(f"[{sec}]")
        lines += [f"{k} = {fmt(v)}" for k, v in kv.items()]
        lines.append("")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(lines), encoding="utf-8")
    return p
