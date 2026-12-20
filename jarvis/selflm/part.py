"""언어 부품 자리에 들어가는 '나눠 맡기' 부품.

- 자체 모델이 넘겨받은 일 종류는 자체 모델이 답한다. 답이 형식에 안 맞으면 그때만 Qwen3 가 대신한다.
- 나머지는 Qwen3 가 답한다 (그 답은 배움 재료 창고에 선생 답으로 쌓인다).
- 넘겨받은 일도 가끔 Qwen3 와 같이 내 보고, 많이 다르면 Qwen3 에 돌려준다.
- 모든 일을 넘겨받으면 Qwen3 를 켜지 않는다 -> 그래픽 메모리·램을 아낀다.
"""

from __future__ import annotations

import logging
import re

from jarvis.core.part import Kind, Needs, Part, PartUnavailable

log = logging.getLogger(__name__)
_JSON_MODES = {"understand", "decide", "browse", "check", "json"}


class LanguageRouter(Part):
    kind = Kind.LANGUAGE
    name = "language-router"
    needs = Needs(ram_mb=0, vram_mb=0)  # 실제 사용량은 안쪽 부품(Qwen3, 자체 모델)이 따로 셈
    source = "자체 구현 (자체 모델 + Qwen3 나눠 맡기)"
    license = "자체 구현"

    def __init__(self, config, registry, teacher) -> None:
        super().__init__(config)
        self.reg = registry
        self.teacher = teacher
        self.student = None   # SelfLMPart
        self.handoff = None
        self._count = 0
        self.notes: list[str] = []

    def _student_ready(self) -> bool:
        return self.student is not None and self.student.available()

    def available(self) -> bool:
        return self.teacher.available() or (self._student_ready() and bool(self.handoff and self.handoff.state["owned"]))

    def _teacher(self, **kw):
        return self.reg.use(self.teacher).call(**kw)

    def _call(self, mode: str, text: str = "", content: str = "", context: str = "", stream=None, private: bool = False) -> object:
        kw = dict(mode=mode, text=text, content=content, context=context)
        if self._student_ready() and self.handoff is not None and self.handoff.owns(mode):
            try:
                out = self.reg.use(self.student).call(**kw)
            except Exception as e:
                log.info("자체 모델 실패, Qwen3 사용: %s", e)
                out = None
            if out is not None:
                self._count += 1
                if self.teacher.available() and self._count % max(1, self.config.selflm.spot_check_every) == 0:
                    try:
                        from jarvis.selflm.data import to_text
                        from jarvis.selflm.handoff import agree

                        t = self._teacher(**kw)
                        note = self.handoff.live_result(mode, agree(mode, to_text(out), to_text(t)))
                        if note:
                            self.notes.append(note)
                    except Exception as e:
                        log.info("확인용 Qwen3 실패: %s", e)
                return out
        if not self.teacher.available():
            raise PartUnavailable("언어 부품(Ollama)이 꺼져 있고, 자체 모델은 이 일을 아직 맡지 않았어요")
        if stream is not None:
            kw["stream"] = stream
        if private:
            kw["private"] = True
        return self._teacher(**kw)


class SelfLMPart(Part):
    """자비스 자체 언어 모델 (PyTorch)."""

    kind = Kind.SELFLM
    name = "jarvis-selflm"
    source = "자체 구현 (jarvis/selflm)"
    license = "자체 구현 (PyTorch BSD-3)"

    def __init__(self, config) -> None:
        super().__init__(config)
        self.model = None

    @property
    def needs(self) -> Needs:  # 모델 크기에 따라 달라짐 (파라미터 x 4바이트 + 여유)
        p = self.config.data_dir / "selflm" / "current.pt"
        mb = int(p.stat().st_size / 2**20 * 1.5) + 200 if p.exists() else 200
        return Needs(ram_mb=mb, vram_mb=0)

    def available(self) -> bool:
        from jarvis.selflm import has_torch

        return has_torch() and (self.config.data_dir / "selflm" / "current.pt").exists()

    def _start(self) -> None:
        import torch

        from jarvis.selflm.model import SelfLM

        ck = torch.load(self.config.data_dir / "selflm" / "current.pt", map_location="cpu", weights_only=False)
        self.model = SelfLM(ck["cfg"])
        self.model.load_state_dict(ck["state"])
        self.model.eval()

    def _stop(self) -> None:
        self.model = None

    def reload(self) -> None:
        if self.running:
            self._start()

    def _call(self, mode: str, text: str = "", content: str = "", context: str = "", stream=None, private: bool = False) -> object:
        from jarvis.selflm.data import prompt_of
        from jarvis.selflm.handoff import parse_json

        p = prompt_of(mode, text, content, context)
        out = self.model.generate(p, max_new=400 if mode in ("code", "chat") else 200).decode("utf-8", errors="replace")
        if mode in _JSON_MODES:
            d = parse_json(out)
            if d is None:
                raise ValueError("자체 모델 답이 JSON 이 아님")
            return d
        if mode == "code":
            m = re.search(r"```(?:python|py)?\s*\n(.*?)```", out, re.S)
            return m.group(1) if m else out
        return out
