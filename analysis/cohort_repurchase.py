"""신규 고객 코호트의 30일 재구매율 — 마케팅팀장 질문에 답한다.

질문: "9월에 처음 구매한 고객들이 8월 고객보다 재구매를 덜 한다는데 정말인가? 왜 그런가?"
정의: input/context.md의 공식 정의를 따른다.
  - 유효 주문: canceled, C로 시작하는 취소 전표, 전표가 상쇄한 원 주문을 뺀 주문
  - 고객: member_id (customer_id는 주문마다 새로 생긴다)
  - 코호트: 첫 유효 주문이 있는 달
  - 30일 재구매: 첫 주문 시각 < t <= 첫 주문 시각 + 30일 에 유효 주문 1건 이상
  - 비교 대상: 데이터 마지막 날까지 30일 관찰이 끝난 코호트만

실행 (di-pipeline 폴더에서):
  C:/Users/shini/anaconda3/python.exe analysis/cohort_repurchase.py
"""
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "input" / "data"
WINDOW = pd.Timedelta(days=30)
CAMPAIGN = "FALL_FIRST"


def load_valid_orders():
    orders = pd.read_csv(DATA / "orders.csv", parse_dates=["order_ts"])
    customers = pd.read_csv(DATA / "customers.csv")
    members = pd.read_csv(DATA / "members.csv")

    is_slip = orders["order_id"].str.startswith("C")
    offset = set(orders.loc[is_slip, "ref_order_id"].dropna())
    valid = orders[
        (orders["status"] != "canceled") & ~is_slip & ~orders["order_id"].isin(offset)
    ]
    valid = valid.merge(customers, on="customer_id", how="left")
    assert valid["member_id"].notna().all(), "member_id로 연결되지 않은 주문이 있다"

    data_end = orders["order_ts"].max().normalize() + pd.Timedelta(days=1)  # 마지막 날 24:00
    return valid, members, data_end


def build_cohort(valid, members, data_end):
    valid = valid.sort_values(["member_id", "order_ts", "order_id"])
    first = valid.groupby("member_id").first().reset_index()
    first = first.rename(columns={"order_ts": "first_ts", "campaign_code": "first_campaign"})
    first["cohort"] = first["first_ts"].dt.strftime("%Y-%m")
    first["coupon"] = (first["first_campaign"] == CAMPAIGN).map({True: "FALL_FIRST", False: "쿠폰 없음"})

    later = valid[["member_id", "order_ts"]].merge(first[["member_id", "first_ts"]], on="member_id")
    in_window = later[
        (later["order_ts"] > later["first_ts"]) & (later["order_ts"] <= later["first_ts"] + WINDOW)
    ]
    first["repurchased"] = first["member_id"].isin(in_window["member_id"])

    first = first.merge(members[["member_id", "signup_channel"]], on="member_id", how="left")

    # 30일 관찰이 끝난 코호트만: 그 달의 마지막 순간 + 30일 <= 데이터 끝
    month_end = first["first_ts"].dt.to_period("M").dt.end_time
    complete = first.groupby("cohort").apply(
        lambda g: (month_end[g.index] + WINDOW <= data_end).all(), include_groups=False
    )
    return first, complete


def rate_table(df, by):
    t = df.groupby(by).agg(고객수=("member_id", "size"), 재구매=("repurchased", "sum"))
    t["재구매율"] = (t["재구매"] / t["고객수"] * 100).round(1)
    return t


def pivot(df, dim, cohorts):
    t = rate_table(df, ["cohort", dim]).reset_index()
    out = t.pivot(index=dim, columns="cohort", values=["고객수", "재구매율"])
    out.columns = [f"{c} {m}" for m, c in out.columns]
    order = [f"{c} {m}" for c in cohorts for m in ("고객수", "재구매율")]
    return out[order].fillna("-")


def mix_adjusted(df, dim, base, target):
    """target 코호트의 그룹별 재구매율에 base 코호트의 구성 비율을 곱한다.
    = 'target 고객이 base와 같은 구성이었다면' 재구매율"""
    r = rate_table(df[df["cohort"] == target], dim)["재구매율"]
    w = df[df["cohort"] == base][dim].value_counts(normalize=True)
    common = r.index.intersection(w.index)
    return round((r[common] * w[common]).sum() / w[common].sum(), 1)


def main():
    valid, members, data_end = load_valid_orders()
    first, complete = build_cohort(valid, members, data_end)
    cohorts = [c for c in sorted(complete.index) if complete[c]][-2:]
    base, target = cohorts
    df = first[first["cohort"].isin(cohorts)]

    print(f"데이터 끝: {data_end:%Y-%m-%d %H:%M} / 30일 관찰이 끝난 코호트: "
          f"{[c for c in complete.index if complete[c]]} / 비교: {base} vs {target}\n")

    print("## 1. 정말인가 — 코호트별 30일 재구매율")
    print(rate_table(df, "cohort").to_markdown(), "\n")

    print(f"## 2. 첫 주문 {CAMPAIGN} 사용 여부로 나누기")
    print(pivot(df, "coupon", cohorts).to_markdown(), "\n")

    print("## 3. 가입 경로(signup_channel)로 나누기")
    print(pivot(df, "signup_channel", cohorts).to_markdown(), "\n")

    print("## 4. 구성 비율 (코호트 안에서 차지하는 %)")
    mix = pd.concat(
        {
            "쿠폰": pd.crosstab(df["coupon"], df["cohort"], normalize="columns"),
            "가입경로": pd.crosstab(df["signup_channel"], df["cohort"], normalize="columns"),
        }
    )
    print((mix * 100).round(1).to_markdown(), "\n")

    print(f"## 5. {target} 코호트 안: 쿠폰 × 가입 경로")
    t = rate_table(df[df["cohort"] == target], ["coupon", "signup_channel"])
    print(t.to_markdown(), "\n")

    print(f"## 6. 구성을 {base}와 같게 맞추면 {target} 재구매율은?")
    actual = rate_table(df, "cohort")["재구매율"]
    for dim in ["coupon", "signup_channel"]:
        print(f"- {dim} 기준 보정: {target} {actual[target]}% → {mix_adjusted(df, dim, base, target)}% "
              f"(비교: {base} {actual[base]}%)")
    no_coupon = df[df["coupon"] == "쿠폰 없음"]
    r = rate_table(no_coupon, "cohort")["재구매율"]
    print(f"- 쿠폰 없는 고객끼리만: {base} {r[base]}% vs {target} {r[target]}%")


if __name__ == "__main__":
    main()
