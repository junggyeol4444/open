"""오픈소스 기능을 같은 규격(core.part.Part)으로 감싼 부품들.

어느 부품도 오픈소스 코드를 복사해 넣지 않는다. 각 라이브러리를 설치해서 부르고,
라이브러리가 없으면 available() 이 False 가 되어 자비스는 그 부품 없이 돌아간다.
"""

from jarvis.config import Config
from jarvis.core.registry import Registry


def register_default_parts(reg: Registry, cfg: Config) -> None:
    from jarvis.parts.code import SandboxCoder
    from jarvis.parts.control import InputController
    from jarvis.parts.hear import FasterWhisperHear
    from jarvis.parts.language import OllamaLanguage
    from jarvis.parts.ocr import PaddleOcrReader
    from jarvis.parts.screen import ScreenWatcher, UiaReader, OllamaVision
    from jarvis.parts.speak import EdgeSpeak, MeloSpeak, WindowsSpeak
    from jarvis.parts.wake import OpenWakeWord
    from jarvis.parts.web import DdgsSearch, SearxngSearch, WebReader, WikipediaSearch
    from jarvis.parts.browser import PlaywrightBrowser
    from jarvis.parts.sherpa import SherpaKoreanHear, SherpaKoreanWake
    from jarvis.parts.embed import OllamaEmbed

    from jarvis.selflm.part import LanguageRouter, SelfLMPart

    # 같은 종류는 먼저 넣은 게 우선
    teacher = OllamaLanguage(cfg)
    router = LanguageRouter(cfg, reg, teacher)  # 자체 모델이 맡은 일은 자체 모델, 나머지는 Qwen3
    router.student = SelfLMPart(cfg)
    reg.add(router)
    reg.add(teacher)
    reg.add(router.student)
    hearers = [FasterWhisperHear(cfg), SherpaKoreanHear(cfg)]
    if cfg.parts.stt_engine == "sherpa-onnx":
        hearers.reverse()
    for h in hearers:
        reg.add(h)
    speakers = [MeloSpeak(cfg), WindowsSpeak(cfg)]
    if cfg.parts.tts_engine == "windows":
        speakers.reverse()
    speakers.insert(0, EdgeSpeak(cfg))   # tts_engine = "edge" 일 때만 쓸 수 있음
    for sp in speakers:
        reg.add(sp)
    wakers = [SherpaKoreanWake(cfg), OpenWakeWord(cfg)]  # 한국어 "자비스" 먼저
    if cfg.parts.wake_engine == "english":
        wakers.reverse()
    for w in wakers:
        reg.add(w)
    reg.add(UiaReader(cfg))        # 윈도우가 알려 주는 화면 구조 (가벼움)
    reg.add(ScreenWatcher(cfg))    # 바뀐 화면만 잡기
    reg.add(PaddleOcrReader(cfg))  # 화면 글자 읽기 (구조가 안 보일 때)
    reg.add(OllamaVision(cfg))     # 화면 이해 (필요할 때만)
    reg.add(InputController(cfg))
    reg.add(SearxngSearch(cfg))    # 내 PC 검색 서버가 있으면 먼저
    reg.add(DdgsSearch(cfg))       # 없으면 ddgs
    reg.add(WikipediaSearch(cfg))  # 다 안 되면 위키백과
    reg.add(WebReader(cfg))
    reg.add(SandboxCoder(cfg))
    reg.add(PlaywrightBrowser(cfg))
    reg.add(OllamaEmbed(cfg))
    from jarvis.parts.calendar import CalendarHub
    from jarvis.parts.home import HomeHub
    from jarvis.parts.mail import MailHub

    reg.add(MailHub(cfg))       # 연결한 메일 계정이 있을 때만 켜짐
    reg.add(CalendarHub(cfg))
    reg.add(HomeHub(cfg))
    from jarvis.parts.weather import Weather

    reg.add(Weather(cfg))       # 날씨 (키 없이, 인터넷 필요)
    from jarvis.parts.news import DdgsNews
    from jarvis.parts.obs import ObsControl

    reg.add(DdgsNews(cfg))      # 뉴스
    reg.add(ObsControl(cfg))    # OBS 방송 (OBS 를 켜 둔 때만 실제로 붙음)
