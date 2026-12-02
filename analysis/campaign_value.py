"""FALL_FIRST 캠페인의 손익을 따져 본다.

① 캠페인 덕분에 더 온 고객 수 (평소 6~8월 평균 대비)
② 쿠폰 고객 vs 쿠폰 없는 9월 고객의 1인당 첫 주문 금액, 30일 재구매 매출, 10월 말까지 누적 순매출
③ 손익분기: 쿠폰 고객 1인당 비용이 얼마 이하면 이득인가 (비용 데이터가 없으므로 기준선)

정의: input/context.md (유효 주문, member_id, 순매출 = qty × unit_price)
주의: 순매출은 매출이지 이익이 아니다. 데이터에 원가·할인액·광고비가 없다.

실행 (di-pipeline 폴더에서):
  C:/Users/shini/anaconda3/python.exe analysis/campaign_value.py
"""
from pathlib import Path

import pandas as pd

from cohort_repurchase import DATA, WINDOW, build_cohort, load_valid_orders

BASE_MONTHS = ["2026-06", "2026-07", "2026-08"]
CAMPAIGN_MONTH = "2026-09"
MARGINS = [0.2, 0.3, 0.4]  # 가정한 이익률(정가 기준) 시나리오 (실제 값은 재무팀에 확인)
DISCOUNT = 0.2  # FALL_FIRST 할인율: 쿠폰 주문 단가가 같은 상품 정가의 80%


def order_amounts():
    items = pd.read_csv(DATA / "order_items.csv")
    return (items["qty"] * items["unit_price"]).groupby(items["order_id"]).sum()


def main():
    valid, members, data_end = load_valid_orders()
    first, _ = build_cohort(valid, members, data_end)
    valid = valid.assign(amount=valid["order_id"].map(order_amounts()))

    # ---------- ① 캠페인 덕분에 더 온 고객 ----------
    members["month"] = pd.to_datetime(members["signup_ts"]).dt.strftime("%Y-%m")
    signup = members[members["signup_channel"] == "social_ad"].groupby("month").size()
    buyers = first[first["signup_channel"] == "social_ad"].groupby("cohort").size()
    total = first.groupby("cohort").size()

    rows = []
    for name, s in [("소셜 광고 가입자", signup), ("소셜 광고 신규 구매 고객", buyers), ("전체 신규 구매 고객", total)]:
        base = s[BASE_MONTHS].mean()
        rows.append({"구분": name, "6~8월 평균": round(base, 1), "9월": int(s[CAMPAIGN_MONTH]),
                     "평소보다 더 온 수": round(s[CAMPAIGN_MONTH] - base, 1),
                     "배수": round(s[CAMPAIGN_MONTH] / base, 1)})
    print("## ① 캠페인 덕분에 더 온 고객 (6~8월 평균 대비)")
    print(pd.DataFrame(rows).set_index("구분").to_markdown(), "\n")

    # ---------- ② 1인당 매출 ----------
    sep = first[first["cohort"] == CAMPAIGN_MONTH][["member_id", "first_ts", "order_id", "coupon"]]
    sep = sep.rename(columns={"order_id": "first_order"})
    o = valid.merge(sep, on="member_id")
    o["is_first"] = o["order_id"] == o["first_order"]
    o["in_30"] = ~o["is_first"] & (o["order_ts"] > o["first_ts"]) & (o["order_ts"] <= o["first_ts"] + WINDOW)

    per = o.groupby("member_id").agg(
        coupon=("coupon", "first"),
        첫주문=("amount", lambda a: a[o.loc[a.index, "is_first"]].sum()),
        재구매30=("amount", lambda a: a[o.loc[a.index, "in_30"]].sum()),
        누적=("amount", "sum"),
        주문수=("order_id", "size"),
    )
    summary = per.groupby("coupon").agg(
        고객수=("첫주문", "size"),
        첫주문_평균=("첫주문", "mean"),
        재구매30_평균=("재구매30", "mean"),
        누적_평균=("누적", "mean"),
        누적_합계=("누적", "sum"),
        주문수_평균=("주문수", "mean"),
    ).round(0)
    summary["주문수_평균"] = per.groupby("coupon")["주문수"].mean().round(2)
    print(f"## ② 9월 신규 고객 1인당 순매출 (원, 10/31까지)")
    print(summary.T.to_markdown(), "\n")

    # 첫 주문 금액 분포 (평균이 극단값에 끌리지 않았는지)
    print("첫 주문 금액 중앙값:", per.groupby("coupon")["첫주문"].median().to_dict(), "\n")

    # ---------- ③ 손익분기 ----------
    cp = summary.loc["FALL_FIRST"]
    nc = summary.loc["쿠폰 없음"]
    n_coupon = int(cp["고객수"])
    inc_share = rows[1]["평소보다 더 온 수"] / rows[1]["9월"]  # 소셜 신규 구매 고객 중 증분 비율
    # FALL_FIRST 쿠폰 주문의 unit_price는 같은 상품 정가의 80% (20% 할인이 이미 반영됨, 2026-12-02 확인)
    # → 원가는 정가 기준이므로 첫 주문 이익 = 정가 × 이익률 − 할인액
    first_list = cp["첫주문_평균"] / (1 - DISCOUNT)
    discount = first_list - cp["첫주문_평균"]
    later = cp["누적_평균"] - cp["첫주문_평균"]
    print("## ③ 손익분기 — 쿠폰 고객 1인당 광고비가 이 금액 이하면 본전 이상 (쿠폰 할인은 이미 뺐다)")
    print(f"(쿠폰 고객 {n_coupon:,}명, 첫 주문 정가 {first_list:,.0f}원 − 할인 {discount:,.0f}원 = 실제 {cp['첫주문_평균']:,.0f}원, "
          f"이후 매출 {later:,.0f}원, 소셜 신규 구매 고객 중 평소보다 더 온 비율 {inc_share:.0%})\n")
    out = []
    for m in MARGINS:
        be_all = first_list * m - discount + later * m
        out.append({"가정 이익률": f"{m:.0%}",
                    "1인당 이익": round(be_all),
                    "1인당 광고비 상한 (전원이 캠페인 덕분이라면)": round(be_all),
                    "1인당 광고비 상한 (증분만 인정하면)": round(be_all * inc_share),
                    "캠페인 총광고비 상한": round(be_all * n_coupon)})
    print(pd.DataFrame(out).set_index("가정 이익률").to_markdown(), "\n")
    print(f"참고: 매출 기준(이익률 100%)이라면 1인당 {cp['누적_평균']:,.0f}원, "
          f"총 {cp['누적_합계']:,.0f}원이 상한. 쿠폰 없는 고객 1인당 누적은 {nc['누적_평균']:,.0f}원")


if __name__ == "__main__":
    main()
