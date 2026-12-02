"""한 달(또는 여러 달)의 핵심 숫자를 공식 정의대로 센다.

정의는 파이프라인의 analysis/definitions.py 한 곳을 그대로 쓴다 (여기서 다시 정의하지 않는다).
사용: python summarize.py 2026-09 [2026-08 ...]
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "analysis"))
import definitions as D  # noqa: E402


def summarize(month):
    orders = D.tables()[0]
    rows = orders[orders["order_ts"].dt.strftime("%Y-%m") == month]
    v = D.valid_orders()
    v = v[v["month"] == month]
    f = D.first_orders()
    return {
        "달": month,
        "주문 행(전체)": len(rows),
        "제외(취소·전표·상쇄)": len(rows) - len(v),
        "유효 주문": len(v),
        "주문 고객 수": v["member_id"].nunique(),
        "신규 고객 수": int((f["cohort"] == month).sum()),
        "순매출(원)": int(v["amount"].sum()),
        "캠페인 유효 주문": int(v["campaign_code"].notna().sum()),
    }


def main():
    for s in (sys.stdout,):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass
    months = sys.argv[1:]
    if not months:
        sys.exit("달을 YYYY-MM 형식으로 하나 이상 넣어 주세요. 예: 2026-09")
    available = sorted(D.valid_orders()["month"].unique())
    bad = [m for m in months if m not in available]
    if bad:
        sys.exit(f"데이터에 없는 달: {bad}. 있는 달: {available[0]} ~ {available[-1]}")
    table = pd.DataFrame([summarize(m) for m in months]).set_index("달").T
    print(table.to_markdown())


if __name__ == "__main__":
    main()
