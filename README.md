# open: 자비스

영화 속 자비스처럼 화면을 보고, 말을 듣고, 먼저 묻거나 알려 주고, 코딩과 컴퓨터 조작을 하는 개인 AI 비서입니다.
윈도우 10/11 PC에서 돌아가도록 만들었습니다.

- **두뇌는 처음부터 만듭니다.** 큰 모델을 미리 학습하는 방식이 아니라, 사람이 배우는 구조(빠른 기억, 느린 지식, 잘 때 정리, 보상 신호, 작은 작업 기억)를 따릅니다.
- **말하기만 빌립니다.** 말을 알아듣고 문장으로 만드는 일만 작은 오픈 모델(Qwen3 1.7B)이 맡고, 이 부분은 학습시키지 않습니다.
- **여러 오픈소스의 좋은 기능을 같은 규격으로 합칩니다.** 오픈소스마다 코드 모양이 달라서, 모든 기능을 `jarvis/core/part.py`의 `Part` 규격 하나로 감쌌습니다. 두뇌는 부품 안쪽을 모르고 이 규격만 봅니다.
- **작게 돌아갑니다.** 평소 램 10GB, 게임과 같이 쓸 때 그래픽 메모리 6GB 정도를 넘지 않게 부품을 필요할 때만 켜고, 넘으면 오래 안 쓴 부품부터 끕니다.

설계 근거는 [docs/자비스_설계서_v2.txt](docs/자비스_설계서_v2.txt)에 있습니다.

## 설치 (윈도우)

PowerShell을 저장소 폴더에서 열고:

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

스크립트가 단계마다 먼저 물어봅니다. 하는 일은 이렇습니다.
1. 파이썬 3.11 확인 (없으면 winget 설치를 물어봄)
2. `.venv` 가상 환경 만들기
3. 자비스와 음성·화면·조작 부품 설치
4. (선택) 화면 글자 인식 PaddleOCR 설치
5. Ollama 확인, 언어 모델 `qwen3:1.7b`와 (선택) 화면 이해 모델 `qwen3-vl:2b` 받기
6. (선택) MeloTTS 한국어 음성. 공식 안내는 윈도우에서 Docker를 권해서, 직접 설치는 실패할 수 있습니다. 실패해도 윈도우 기본 음성으로 말합니다.
7. `%USERPROFILE%\.jarvis\jarvis.toml` 설정 파일 만들기, 부품 점검

윈도우에 한국어 음성이 없으면 설정 > 시간 및 언어 > 언어 및 지역 > 한국어에서 음성 팩을 설치하세요.

## 실행

```bat
run.bat            :: 글로 대화
run-voice.bat      :: "hey jarvis" 또는 Ctrl+Alt+J 로 부르면 듣고 말로 대답
run.bat doctor     :: 어떤 부품을 쓸 수 있는지 보기
run.bat sleep      :: 지금 기억 정리(수면) 한 번
```

대화 중 명령어: `/부품`, `/한도`, `/수면`, `/기억`, `/기술`, `/기술저장 이름 설명`, `/계속`, `/끝`

말 예시:
- `이거 기억해 내 그래픽카드는 3080 Ti` → 바로 기억, 수면 때 장기 기억으로 정리
- `10분 뒤에 스트레칭 알려줘` → 알림
- `메모장 열어줘`, `ctrl+s 눌러줘`, `아래로 스크롤`
- `화면 봐줘` → 지금 창의 버튼과 글자에 번호를 붙여 보여 줌 → `3번 눌러줘`
- `화면에서 메모장 열고 안녕이라고 써줘` → 화면을 보면서 여러 걸음으로 직접 조작
- `1부터 100까지 소수 구하는 코드 짜줘` → 코드 쓰기, 실행, 오류 나면 고치기 (최대 3번)
- ```` ```python ... ``` ```` → 격리 폴더에서 실행
- `잘했어` / `틀렸어` → 바로 전 행동의 결과를 고쳐 적고, 수면 때 배움

## 구조

```
jarvis/
  core/       part.py (공통 부품 규격), registry.py (부품 켜고 끄기), budget.py (자원 한도)
  mind/       사람의 학습 구조를 따른 두뇌
    working_memory.py  작업 기억: 칸 5개 (사람은 3~5덩어리)
    episodic.py        빠른 기억: 겪은 일을 바로 SQLite에 기록, 장기 기억(사실 줄), 알림
    knowledge.py       느린 지식: 처음부터 학습하는 작은 신경망 (numpy, CPU), 수면 때만 바뀜
    reward.py          보상 신호: 예상과 결과의 차이 -> 중요도, 호기심 목록
    skills.py          기술 기억: 할 줄 알게 된 일을 코드로 저장, 성공·실패 기록
    sleep.py           수면: 중요한 기억을 더 자주, 예전 기억과 섞어 재생 -> 학습 -> 시험 -> 나빠지면 되돌림
                       사실을 장기 기억으로, 여러 번 성공한 코드를 기술로, 계속 실패한 기술은 보관
    thinker.py         생각 루프: 이해 -> 기억 꺼내기 -> 행동 후보 -> 결과 예상 -> 안전 장치 -> 실행 -> 보상 -> 기록
    agent.py           화면 보고 여러 걸음 조작 (스카이다이브 역할)
    proactive.py       먼저 말 걸기: 알림, 호기심, 수면 시간
  parts/      오픈소스 기능을 같은 규격으로 감싼 부품
  safety/     권한 단계 (자동 / 알리고 진행 / 먼저 물어봄), 행동 기록
```

## 부품과 가져온 오픈소스

오픈소스 코드를 복사해 넣지 않고, 라이브러리로 설치해서 부르거나 서버로 부릅니다. 같은 일을 하는 부품을 바꿔 끼워도 두뇌 코드는 그대로입니다.

| 역할 | 부품 | 가져온 오픈소스 (라이선스) | 가져온 기능 |
|---|---|---|---|
| 언어 | `OllamaLanguage` | Ollama (MIT) + Qwen3 1.7B (Apache-2.0) | 말 알아듣기, 문장 만들기, 다음 조작 고르기, 코드 쓰기 |
| 귀 | `FasterWhisperHear` | faster-whisper (MIT) | CPU int8 음성 인식 |
| 호출어 | `OpenWakeWord` | openWakeWord (코드 Apache-2.0, 기본 모델 CC BY-NC-SA 4.0) | "hey jarvis" |
| 입 | `WindowsSpeak` / `MeloSpeak` | 윈도우 SAPI5 (comtypes, MIT) / MeloTTS (MIT) | 한국어 음성 |
| 끼어들기 | `parts/audio.py` | 방식 참고: Pipecat | 자비스가 말할 때 사용자가 말하면 멈춤 |
| 눈 (구조) | `UiaReader` | pywinauto (BSD-3) | 지금 창의 버튼·글자를 번호 붙여 읽기 (방식 참고: OpenSky, localdive) |
| 눈 (화면) | `ScreenWatcher` | python-mss (MIT) | 바뀐 화면만 잡기 (방식 참고: Freefall) |
| 눈 (글자) | `PaddleOcrReader` | PaddleOCR (Apache-2.0) | 구조가 안 보이는 화면(게임 등)의 한국어 글자와 위치 |
| 눈 (이해) | `OllamaVision` | Qwen3-VL 2B (Apache-2.0) | 화면 설명 |
| 손 | `InputController` | pynput (LGPL-3.0) | 클릭, 입력, 단축키, 스크롤, 프로그램·주소 열기. 마우스를 움직이면 멈춤 (스카이다이브 방식) |
| 검색 | `SearxngSearch` | SearXNG (AGPL-3.0, 서버로만 부름) | 웹 검색 |
| 읽기 | `WebReader` | 자체 구현 (방식 참고: Crawl4AI) | 웹 페이지 본문 |
| 코딩 | `SandboxCoder` + 생각 루프 | 자체 구현 (방식 참고: OpenHands, Aider) | 격리 폴더에서 쓰고, 실행하고, 고치기 |
| 기억 | `mind/episodic.py`, `app.write_memory_files` | 방식 참고: OpenClaw, Mem0 | 장기 기억 + 날짜별 노트 (`MEMORY.md`, `notes/`) |
| 수면 | `mind/sleep.py` | 방식 참고: OpenClaw·Letta 드리밍, 상호보완 학습 시스템 이론 | 기억 재생·정리 |
| 기술 | `mind/skills.py` | 방식 참고: Voyager, Hermes Agent | 경험에서 기술 만들고 고치기 |
| 먼저 말 걸기 | `mind/proactive.py` | 방식 참고: OpenClaw 예약 실행·하트비트 | 알림, 호기심, 수면 |

## 안전 장치

- **자동:** 보기, 듣기, 기억, 검색, 대화
- **알리고 진행:** 격리 폴더(`%USERPROFILE%\.jarvis\sandbox`)에서 코드 실행, 시킨 화면 조작
- **먼저 물어봄:** 말이나 화면 요소에 삭제·설치·결제·보내기·메일·로그인·계정 같은 말이 있으면 무조건
- 마우스를 움직이면 자비스의 조작이 바로 멈춥니다. `/계속`으로 다시 이어 갑니다.
- 모든 행동은 `%USERPROFILE%\.jarvis\actions.jsonl`에 남습니다.

## 데이터 위치

`%USERPROFILE%\.jarvis\` 아래: `memory.sqlite`(빠른 기억), `knowledge.npz`(느린 지식), `skills\`(기술), `MEMORY.md`와 `notes\`(사람이 읽는 기억), `jarvis.toml`(설정)

## 확인 상태

- 두뇌와 부품 흐름: `tests/test_core.py`, `test_mind.py`, `test_app.py`, `test_features.py`
- 윈도우 실제 부품(화면 잡기, 메모장 화면 구조 읽기와 입력, 윈도우 음성, 음성 인식, 호출어, 글자 인식): `tests/test_windows_real.py`를 GitHub Actions 윈도우 환경(`.github/workflows/windows.yml`)에서 돌립니다. 8개 모두 통과했습니다.
- 윈도우 + Ollama 언어 부품(이해, 기억을 쓴 대화, 코드 쓰고 검사하기, 메모장 화면을 보고 다음 걸음 고르기): `tests/test_windows_ollama.py`. Qwen3 1.7B는 4개 모두 통과했고, 0.6B는 코드 결과가 틀려서 1.7B를 기본으로 했습니다. 그 환경(그래픽카드 없음)에서 잰 자비스+Ollama 램은 1.7B 약 2GB, 0.6B 약 1.2GB입니다.
- 설치 스크립트: 깨끗한 윈도우 환경에서 `install.ps1 -Yes -SkipOllama -SkipOcr -SkipMelo`로 설치한 뒤 `run.bat doctor`와 `run.bat` 글 대화를 돌려 통과했습니다. Ollama, 글자 인식, MeloTTS 설치 단계는 이 시험에서 건너뛰었습니다.
- MeloTTS(공식 안내는 윈도우에서 Docker 권장)와 SearXNG 검색 서버는 시험하지 않았습니다.
- 마이크 녹음, 스피커 재생, 말 끊기, 호출어로 실제로 부르기는 테스트 환경에 소리 장치가 없어서 확인하지 못했습니다. 실제 PC에서 확인이 필요합니다.
- 각 부품의 실제 램·그래픽 메모리 사용량은 대부분 공개 수치가 없어서, 부품의 `needs` 값은 예상치입니다. 실제 PC에서 `/한도`로 재고 고쳐야 합니다.
- 처음부터 만든 느린 지식이 쓰면서 얼마나 좋아지는지는 실제로 써 봐야 압니다.

## 저장소 라이선스

이 저장소의 라이선스는 아직 정하지 않았습니다. 가져다 쓰는 부품들의 라이선스는 위 표에 있습니다. openWakeWord 기본 모델은 비상업용이고, SearXNG는 AGPL이라 서버로만 부릅니다.
