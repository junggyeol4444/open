"""공통 부품 규격.

오픈소스마다 코드 모양이 다 다르다. 그래서 자비스는 모든 기능을 이 규격 하나로 감싼다.
- 무엇을 하는지(kind)와 이름(name)
- 켜는 데 드는 대략의 램·그래픽 메모리(needs)
- 설치돼 있는지(available), 켜기(start), 끄기(stop), 일 시키기(call)
- 어떤 오픈소스에서 왔는지와 라이선스(source, license)

두뇌(mind)는 부품 안쪽을 모르고 이 규격만 본다.
그래서 같은 일을 하는 부품을 바꿔 끼워도 두뇌 코드는 바뀌지 않는다.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from enum import Enum
from typing import Any


class Kind(str, Enum):
    LANGUAGE = "language"       # 말 알아듣기·문장 만들기 (빌려 쓰는 언어 부품)
    HEAR = "hear"               # 음성 인식
    SPEAK = "speak"             # 음성 출력
    WAKE = "wake"               # 호출어 감지
    SEE = "see"                 # 화면 보기
    ACT = "act"                 # 마우스·키보드 조작
    SEARCH = "search"           # 웹 검색
    READ = "read"               # 웹 페이지 읽기
    CODE = "code"               # 코드 작성·실행
    BROWSE = "browse"           # 브라우저 조작
    EMBED = "embed"             # 뜻으로 찾기용 숫자 벡터 만들기
    SELFLM = "selflm"           # 자비스 자체 언어 모델 (처음부터 만들고 스스로 커짐)
    MAIL = "mail"               # 메일 읽기·보내기 (여러 계정)
    CALENDAR = "calendar"       # 일정 보기·추가 (여러 서비스)
    HOME = "home"               # 스마트홈 기기 (여러 플랫폼)
    WEATHER = "weather"         # 날씨 (Open-Meteo, 키 없이)
    STREAM = "stream"           # 방송 프로그램 조작 (OBS)
    NEWS = "news"               # 뉴스 찾기


@dataclass(frozen=True)
class Needs:
    ram_mb: int = 0
    vram_mb: int = 0


class PartUnavailable(RuntimeError):
    """부품에 필요한 라이브러리나 서버가 없을 때."""


class Part:
    kind: Kind
    name: str = "part"
    needs: Needs = Needs()
    source: str = ""     # 가져온 오픈소스 (저장소 주소 등)
    license: str = ""    # 그 오픈소스의 라이선스

    def __init__(self, config: Any = None) -> None:
        self.config = config
        self.running = False
        self.last_used = 0.0

    # --- 부품마다 다시 쓰는 부분 ---------------------------------------
    def available(self) -> bool:
        """이 PC에서 쓸 수 있는지 (라이브러리 설치, 서버 실행 여부)."""
        return True

    def _start(self) -> None:
        pass

    def _stop(self) -> None:
        pass

    def _call(self, **kwargs: Any) -> Any:
        raise NotImplementedError

    # --- 공통 동작 -------------------------------------------------------
    def start(self) -> None:
        if self.running:
            return
        if not self.available():
            raise PartUnavailable(f"{self.name}: 이 PC에서 쓸 수 없어요 (설치 또는 서버 확인 필요)")
        self._start()
        self.running = True

    def stop(self) -> None:
        if not self.running:
            return
        self._stop()
        self.running = False

    def call(self, **kwargs: Any) -> Any:
        if not self.running:
            self.start()
        self.last_used = time.monotonic()
        return self._call(**kwargs)

    def describe(self) -> dict:
        return {
            "kind": self.kind.value,
            "name": self.name,
            "ram_mb": self.needs.ram_mb,
            "vram_mb": self.needs.vram_mb,
            "source": self.source,
            "license": self.license,
            "running": self.running,
        }
