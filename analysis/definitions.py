"""공식 정의 한 곳 — 모든 분석과 스킬은 이 파일만 쓴다.

정의 출처: input/context.md (재무팀·CRM팀 합의)
  - 고객: 회원(member_id) 한 명. customer_id는 주문마다 새로 생기므로 customers.csv로 잇는다
  - 유효 주문: canceled, C로 시작하는 취소 전표, 전표가 상쇄한 원 주문(ref_order_id)을 뺀 주문
  - 코호트: 첫 유효 주문이 있는 달
  - N일 재구매: 첫 주문 시각 < t <= 첫 주문 시각 + N일 에 유효 주문 1건 이상
  - 순매출: 유효 주문의 qty × unit_price
  - 비교 대상: 데이터 마지막 날까지 관찰이 끝난 코호트만

데이터에서 자동으로 정하는 것: 데이터 끝 날짜, 관찰이 끝난 코호트, 비교할 두 달, 캠페인 코드, 할인율.
"""
import sys
from functools import lru_cache
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config  # noqa: E402


@lru_cache(maxsize=1)
def tables():
    d = config.DATA_DIR
    orders = pd.read_csv(d / "orders.csv", parse_dates=["order_ts"])
    items = pd.read_csv(d / "order_items.csv")
    customers = pd.read_csv(d / "customers.csv")
    members = pd.read_csv(d / "members.csv", parse_dates=["signup_ts"])
    events = pd.read_csv(d / "events.csv", parse_dates=["event_ts"])
    return orders, items, customers, members, events


def data_end():
    """데이터 마지막 날의 다음 날 0시 (관찰 기간 계산 기준)."""
    orders = tables()[0]
    return orders["order_ts"].max().normalize() + pd.Timedelta(days=1)


@lru_cache(maxsize=1)
def valid_orders():
    orders, items, customers, _, _ = tables()
    is_slip = orders["order_id"].str.startswith("C")
    offset = set(orders.loc[is_slip, "ref_order_id"].dropna())
    v = orders[(orders["status"] != "canceled") & ~is_slip & ~orders["order_id"].isin(offset)].copy()
    v = v.merge(customers, on="customer_id", how="left")
    if v["member_id"].isna().any():
        raise ValueError("member_id로 이어지지 않는 유효 주문이 있다 (customers.csv 확인)")
    v["amount"] = v["order_id"].map(order_amounts())
    v["month"] = v["order_ts"].dt.strftime("%Y-%m")
    return v.sort_values(["member_id", "order_ts", "order_id"]).reset_index(drop=True)


@lru_cache(maxsize=1)
def order_amounts():
    items = tables()[1]
    return (items["qty"] * items["unit_price"]).groupby(items["order_id"]).sum()


@lru_cache(maxsize=1)
def main_category():
    """주문에서 금액이 가장 큰 카테고리."""
    items = tables()[1].assign(amount=lambda d: d["qty"] * d["unit_price"])
    g = items.groupby(["order_id", "category"])["amount"].sum().reset_index()
    return g.sort_values("amount", ascending=False).drop_duplicates("order_id").set_index("order_id")["category"]


@lru_cache(maxsize=1)
def first_orders():
    """고객(회원)마다 한 행: 첫 유효 주문, 코호트, 쿠폰, 재구매, 가입 경로, 두 번째 주문."""
    v = valid_orders()
    members = tables()[3]
    v = v.assign(n=v.groupby("member_id").cumcount() + 1)
    f = v[v["n"] == 1].rename(columns={"order_ts": "first_ts", "order_id": "first_order",
                                       "campaign_code": "first_campaign", "amount": "first_amt"})
    s = v[v["n"] == 2].set_index("member_id")
    f = f[["member_id", "first_ts", "first_order", "first_campaign", "first_amt", "month"]].rename(columns={"month": "cohort"})
    f["coupon"] = f["first_campaign"].notna()
    f["second_ts"] = f["member_id"].map(s["order_ts"])
    f["second_amt"] = f["member_id"].map(s["amount"])
    f["days_to_2nd"] = (f["second_ts"] - f["first_ts"]).dt.total_seconds() / 86400
    f["first_cat"] = f["first_order"].map(main_category())
    f = f.merge(members[["member_id", "signup_channel", "signup_ts"]], on="member_id", how="left")
    for days, col in [(config.WINDOW_DAYS, "rep"), (config.LONG_WINDOW_DAYS, "rep_long")]:
        f[col] = f["days_to_2nd"].le(days).fillna(False)
    return f.reset_index(drop=True)


def cohort_complete(month, days=None):
    days = days or config.WINDOW_DAYS
    return pd.Period(month, "M").end_time + pd.Timedelta(days=days) <= data_end()


def complete_cohorts(days=None):
    return [c for c in sorted(first_orders()["cohort"].unique()) if cohort_complete(c, days)]


def comparison_months():
    """비교할 두 달: 관찰이 끝난 마지막 두 코호트 (지난달, 이번 달)."""
    done = complete_cohorts()
    if len(done) < 2:
        raise ValueError(f"관찰이 끝난 코호트가 두 달 미만이다: {done}")
    return done[-2], done[-1]


def campaign_codes():
    return sorted(valid_orders()["campaign_code"].dropna().unique())


def campaign_start_month():
    v = valid_orders()
    m = v.loc[v["campaign_code"].notna(), "month"]
    return m.min() if len(m) else None


def baseline_months(upto):
    """'평소' = 캠페인이 처음 나온 달 이전의, 관찰이 끝난 코호트 (upto 이전까지)."""
    start = campaign_start_month()
    return [c for c in complete_cohorts() if c < upto and (start is None or c < start)]


def discount_rate():
    """쿠폰 주문 단가가 같은 상품의 쿠폰 없는 주문 단가보다 얼마나 낮은가 (같은 달 기준)."""
    orders, items, *_ = tables()
    v = valid_orders()[["order_id", "campaign_code", "month"]]
    it = items.merge(v, on="order_id")
    it["coupon"] = it["campaign_code"].notna()
    p = it.groupby(["month", "product_id", "coupon"])["unit_price"].mean().unstack()
    if True not in p.columns or False not in p.columns:
        return 0.0
    ratio = (p[True] / p[False]).dropna()
    return round(1 - ratio.median(), 3) if len(ratio) else 0.0
