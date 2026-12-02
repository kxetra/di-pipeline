"""쿠폰 고객이 다시 오게 할 방법(유지 장치)을 찾는다.

① 다시 오는 첫 구매: 첫 구매 카테고리별 30일 재구매율, 쿠폰 고객 vs 쿠폰 없는 고객의 첫 구매 비교
② 다시 살 시점: 카테고리별 첫 구매 → 두 번째 구매까지 걸린 날
③ 추천의 가치: 가입 경로별 1인당 매출과 리텐션
④ 두 번째 구매 쿠폰 손익: 재구매율이 몇 %p 올라야 본전인가

정의: input/context.md (유효 주문, member_id, 첫 유효 주문 월 코호트, 30일 재구매, 순매출 = qty × unit_price)
첫 구매 카테고리 = 첫 주문에서 금액이 가장 큰 카테고리
공정 비교 기간: ②③은 60일 이상 관찰된 6~8월 코호트

실행 (di-pipeline 폴더에서):
  C:/Users/shini/anaconda3/python.exe analysis/retention_levers.py
"""
import pandas as pd

from cohort_repurchase import DATA, build_cohort, load_valid_orders

BASE = ["2026-06", "2026-07", "2026-08"]
DONE30 = ["2026-06", "2026-07", "2026-08", "2026-09"]
COUPONS = [3000, 5000, 10000]
MARGINS = [0.2, 0.3, 0.4]
TARGET = 0.278  # 쿠폰 없는 9월 고객의 30일 재구매율


def md(df):
    return df.to_markdown()


def main():
    valid, members, data_end = load_valid_orders()
    first, _ = build_cohort(valid, members, data_end)
    items = pd.read_csv(DATA / "order_items.csv")
    items["amount"] = items["qty"] * items["unit_price"]
    amount = items.groupby("order_id")["amount"].sum()
    main_cat = (items.groupby(["order_id", "category"])["amount"].sum()
                .reset_index().sort_values("amount", ascending=False)
                .drop_duplicates("order_id").set_index("order_id")["category"])

    first["first_cat"] = first["order_id"].map(main_cat)
    first["first_amt"] = first["order_id"].map(amount)

    v = valid.sort_values(["member_id", "order_ts", "order_id"]).copy()
    v["n"] = v.groupby("member_id").cumcount() + 1
    v["amount"] = v["order_id"].map(amount)
    second = v[v["n"] == 2].set_index("member_id")
    first["second_ts"] = first["member_id"].map(second["order_ts"])
    first["second_amt"] = first["member_id"].map(second["amount"])
    first["days_to_2nd"] = (first["second_ts"] - first["first_ts"]).dt.total_seconds() / 86400

    def rate(df, by):
        t = df.groupby(by).agg(고객수=("member_id", "size"), 재구매=("repurchased", "sum"))
        t["30일 재구매율(%)"] = (t["재구매"] / t["고객수"] * 100).round(1)
        return t

    # ================= ① 다시 오는 첫 구매 =================
    print("# ① 다시 오는 첫 구매\n")
    d = first[first["cohort"].isin(DONE30) & (first["coupon"] == "쿠폰 없음")]
    print("### 쿠폰 없는 6~9월 고객: 첫 구매 카테고리별 30일 재구매율")
    print(md(rate(d, "first_cat").sort_values("30일 재구매율(%)", ascending=False)), "\n")

    sep = first[first["cohort"] == "2026-09"]
    print("### 9월 고객: 쿠폰 여부 × 첫 구매 카테고리 (고객 수, 30일 재구매율 %)")
    t = rate(sep, ["first_cat", "coupon"]).reset_index()
    p = t.pivot(index="first_cat", columns="coupon", values=["고객수", "30일 재구매율(%)"])
    p.columns = [f"{c} {m}" for m, c in p.columns]
    print(md(p), "\n")

    print("### 9월 고객: 첫 구매 카테고리 구성 비율 (%)")
    print(md((pd.crosstab(sep["first_cat"], sep["coupon"], normalize="columns") * 100).round(1)), "\n")

    print("### 9월 고객: 첫 주문 금액과 상품 수")
    n_items = items.groupby("order_id")["qty"].sum()
    sep = sep.assign(first_qty=sep["order_id"].map(n_items))
    print(md(sep.groupby("coupon").agg(고객수=("member_id", "size"),
                                       첫주문_평균=("first_amt", "mean"), 첫주문_중앙값=("first_amt", "median"),
                                       상품수_평균=("first_qty", "mean")).round(1)), "\n")

    # ================= ② 다시 살 시점 =================
    print("# ② 다시 살 시점 (6~8월 코호트, 두 번째 구매를 한 고객)\n")
    b = first[first["cohort"].isin(BASE) & first["days_to_2nd"].notna()]
    t = b.groupby("first_cat")["days_to_2nd"].describe(percentiles=[.25, .5, .75])[["count", "25%", "50%", "75%"]].round(1)
    t.columns = ["두 번째 구매 고객", "25% 지점(일)", "중앙값(일)", "75% 지점(일)"]
    print(md(t), "\n")
    bins = [0, 7, 14, 30, 60, 90, 999]
    labels = ["1~7일", "8~14일", "15~30일", "31~60일", "61~90일", "91일~"]
    dist = pd.cut(b["days_to_2nd"], bins=bins, labels=labels).value_counts(normalize=True).reindex(labels) * 100
    print("### 두 번째 구매까지 걸린 날 분포 (%)")
    print(md(dist.round(1).to_frame("비율(%)")), "\n")

    # ================= ③ 추천의 가치 =================
    print("# ③ 추천의 가치 (6~8월 코호트, 첫 구매 후 60일 기준)\n")
    b = first[first["cohort"].isin(BASE)][["member_id", "first_ts", "signup_channel", "repurchased"]]
    o = v.merge(b, on="member_id")
    o60 = o[o["order_ts"] <= o["first_ts"] + pd.Timedelta(days=60)]
    rev60 = o60.groupby("member_id")["amount"].sum()
    rep60 = o60.groupby("member_id").size().gt(1)
    b = b.assign(rev60=b["member_id"].map(rev60), rep60=b["member_id"].map(rep60))
    t = b.groupby("signup_channel").agg(고객수=("member_id", "size"),
                                        재구매30=("repurchased", "mean"), 재구매60=("rep60", "mean"),
                                        매출60=("rev60", "mean"))
    t["재구매30"] = (t["재구매30"] * 100).round(1)
    t["재구매60"] = (t["재구매60"] * 100).round(1)
    t["매출60"] = t["매출60"].round(0)
    t.columns = ["고객수", "30일 재구매율(%)", "60일 재구매율(%)", "1인당 60일 순매출(원)"]
    print(md(t.sort_values("1인당 60일 순매출(원)", ascending=False)), "\n")

    # ================= ④ 두 번째 구매 쿠폰 손익 =================
    print("# ④ 두 번째 구매 쿠폰 손익 (9월 FALL_FIRST 쿠폰 고객)\n")
    cp = first[(first["cohort"] == "2026-09") & (first["coupon"] == "FALL_FIRST")]
    n = len(cp)
    r0 = cp["repurchased"].mean()
    s30 = cp[cp["repurchased"]]
    sec = s30["second_amt"]
    V = sec.mean()
    print(f"쿠폰 고객 {n:,}명, 지금 30일 재구매율 r0 = {r0:.1%} ({int(cp['repurchased'].sum())}명)")
    print(f"30일 안에 재구매한 쿠폰 고객의 두 번째 주문 금액: 평균 {V:,.0f}원, 중앙값 {sec.median():,.0f}원 "
          f"(쿠폰 없는 9월 고객의 두 번째 주문 평균 "
          f"{first[(first['cohort'] == '2026-09') & (first['coupon'] == '쿠폰 없음') & first['repurchased']]['second_amt'].mean():,.0f}원)\n")

    print("가정: 쿠폰 고객 전원에게 두 번째 구매 쿠폰을 주고, 다시 사는 사람만 쓴다(쿠폰 없이도 살 사람도 쓴다).")
    print("본전 재구매율 r1: (r1 − r0) × V × 이익률 = r1 × 쿠폰 금액  →  r1 = r0 × V×m ÷ (V×m − 쿠폰)\n")
    rows = []
    for c in COUPONS:
        for m in MARGINS:
            vm = V * m
            if vm <= c:
                r1, up, gain = None, None, n * ((TARGET - r0) * vm - c * TARGET)
            else:
                r1 = r0 * vm / (vm - c)
                up = (r1 - r0) * 100
                gain = n * ((TARGET - r0) * vm - c * TARGET)
            rows.append({"쿠폰 금액": f"{c:,}원", "이익률": f"{m:.0%}",
                         "두 번째 주문 1건 이익(원)": round(vm),
                         "본전 재구매율": "불가(1건 이익 < 쿠폰)" if r1 is None else f"{r1:.1%}",
                         "필요한 증가폭(%p)": "-" if up is None else round(up, 1),
                         "27.8%까지 오르면 1,058명 기준 순이익(원)": round(gain)})
    print(md(pd.DataFrame(rows).set_index(["쿠폰 금액", "이익률"])), "\n")
    print("참고: 순이익 = 늘어난 재구매의 이익 − 쿠폰 비용(쿠폰 없이도 샀을 사람 몫 포함). 광고비·운영비는 뺐다.")


if __name__ == "__main__":
    main()
