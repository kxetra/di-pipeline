"""파이프라인 설정값 — 가정과 기준은 여기 한 곳에서만 바꾼다.

데이터에서 자동으로 정하는 것(비교할 달, 캠페인 코드, 할인율, 데이터 끝 날짜)은 여기 두지 않는다.
여기에는 사람이 정하는 가정값만 둔다. 재무 자료를 받으면 MARGIN을 실제 값으로 바꾼다.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "input" / "data"
OUTPUT_DIR = ROOT / "outputs"

WINDOW_DAYS = 30            # 재구매 관찰 기간 (input/context.md 공식 정의)
REVISIT_DAYS = 7            # 선행 지표: 첫 구매 후 재방문을 보는 기간
LONG_WINDOW_DAYS = 60       # 고객층 비교에 쓰는 긴 관찰 기간

MARGIN = 0.30               # 이익률(정가 기준) 가정 — 재무팀 자료로 바꿀 것
MARGIN_SCENARIOS = [0.20, 0.30, 0.40]
REWARD_AMOUNT = 3000        # 두 번째 구매 적립금 실험 금액
REWARD_REJECTED = 10000     # 권하지 않는 안으로 검토하는 금액
LIFT_SCENARIOS = [0.03, 0.05]  # 적립금 효과 가정(재구매율 증가폭). 본전선은 자동 계산

ALPHA_Z = 1.96              # 유의수준 5%(양측)
POWER_Z = 0.8416            # 검정력 80%
