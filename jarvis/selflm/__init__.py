"""자비스 자체 언어 모델 (처음부터 만들고, 스스로 커지고, 천천히 Qwen3 일을 넘겨받는다).

- model.py   : 바이트 단위 작은 트랜스포머와 "배운 걸 유지한 채 커지기" (층 쌓기, 넓히기)
- data.py    : 배움 재료 창고(corpus)에서 학습 예제 만들기
- trainer.py : 잘 때 학습, 시험 손실 기록, 커질 때 판단, 버전별 저장(지우지 않음)
- handoff.py : 일 종류별로 Qwen3 답과 비교해서 점수 매기기, 기준을 넘으면 넘겨받기
PyTorch(BSD-3) 가 있어야 돈다. 없으면 자비스는 Qwen3 만 쓰고 재료만 계속 쌓는다.
"""

import importlib.util


def has_torch() -> bool:
    return importlib.util.find_spec("torch") is not None
