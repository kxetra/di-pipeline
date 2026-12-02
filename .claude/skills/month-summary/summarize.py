"""한 달(또는 여러 달)의 핵심 숫자를 input/context.md 공식 정의대로 센다.

사용: python summarize.py 2026-09 [2026-08 ...]
"""
import sys
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parents[3] / "input" / "data"


def load():
    orders = pd.read_csv(DATA / "orders.csv", parse_dates=["order_ts"])
    items = pd.read_csv(DATA / "order_items.csv")
    customers = pd.read_csv(DATA / "customers.csv")

    is_slip = orders["order_id"].str.startswith("C")
    offset = set(orders.loc[is_slip, "ref_order_id"].dropna())
    orders["valid"] = (
        (orders["status"] != "canceled") & ~is_slip & ~orders["order_id"].isin(offset)
    )
    orders = orders.merge(customers, on="customer_id", how="left")
    orders["month"] = orders["order_ts"].dt.strftime("%Y-%m")

    sales = (items["qty"] * items["unit_price"]).groupby(items["order_id"]).sum()
    orders["amount"] = orders["order_id"].map(sales).fillna(0)

    valid = orders[orders["valid"]]
    first = valid.groupby("member_id")["order_ts"].min().dt.strftime("%Y-%m")
    return orders, valid, first


def summarize(month, orders, valid, first):
    rows = orders[orders["month"] == month]
    v = valid[valid["month"] == month]
    return {
        "달": month,
        "주문 행(전체)": len(rows),
        "제외(취소·전표·상쇄)": len(rows) - len(v),
        "유효 주문": len(v),
        "주문 고객 수": v["member_id"].nunique(),
        "신규 고객 수": int((first == month).sum()),
        "순매출(원)": int(v["amount"].sum()),
        "FALL_FIRST 유효 주문": int((v["campaign_code"] == "FALL_FIRST").sum()),
    }


def main():
    months = sys.argv[1:]
    if not months:
        sys.exit("달을 YYYY-MM 형식으로 하나 이상 넣어 주세요. 예: 2026-09")
    orders, valid, first = load()
    available = sorted(orders["month"].unique())
    bad = [m for m in months if m not in available]
    if bad:
        sys.exit(f"데이터에 없는 달: {bad}. 있는 달: {available[0]} ~ {available[-1]}")
    table = pd.DataFrame([summarize(m, orders, valid, first) for m in months]).set_index("달").T
    print(table.to_markdown() if hasattr(table, "to_markdown") else table.to_string())


if __name__ == "__main__":
    main()
