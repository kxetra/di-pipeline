"""행동 데이터(웹 이벤트)로 쿠폰 고객의 심리 가설을 확인하고, 실험의 표본 크기를 계산한다.

가설 (행동경제학)
  H1 충동·저관여 구매: 쿠폰 고객은 첫 구매 전에 덜 살펴봤다 (세션·상품 보기 수가 적다)
  H2 기준 가격(앵커링): 쿠폰 고객은 첫 구매 뒤 다시 와서 장바구니까지 담지만 정가라서 사지 않는다
  H3 관심 없음: 쿠폰 고객은 첫 구매 뒤 아예 다시 오지 않는다
선행 지표: 첫 구매 후 7일 안에 다시 방문했는지가 30일 재구매를 얼마나 예측하나

정의: input/context.md. 9월 코호트(쿠폰 vs 쿠폰 없음)와 캠페인 전 6~8월 social_ad 고객을 비교한다.
실행 (di-pipeline 폴더에서):
  C:/Users/shini/anaconda3/python.exe analysis/behavior_signals.py
"""
import math

import pandas as pd

from cohort_repurchase import DATA, build_cohort, load_valid_orders


def md(df):
    return df.to_markdown()


def n_per_group(p0, lift, alpha_z=1.96, power_z=0.8416):
    """두 비율 비교에 필요한 그룹당 표본 (양측 5%, 검정력 80%)"""
    p1 = p0 + lift
    return math.ceil((alpha_z + power_z) ** 2 * (p0 * (1 - p0) + p1 * (1 - p1)) / lift ** 2)


def main():
    valid, members, data_end = load_valid_orders()
    first, _ = build_cohort(valid, members, data_end)
    ev = pd.read_csv(DATA / "events.csv", parse_dates=["event_ts"])
    ev = ev[ev["member_id"].notna()]

    first["group"] = None
    first.loc[(first["cohort"] == "2026-09") & (first["coupon"] == "FALL_FIRST"), "group"] = "9월 쿠폰 고객"
    first.loc[(first["cohort"] == "2026-09") & (first["coupon"] == "쿠폰 없음"), "group"] = "9월 쿠폰 없는 고객"
    first.loc[first["cohort"].isin(["2026-06", "2026-07", "2026-08"]) & (first["signup_channel"] == "social_ad"),
              "group"] = "6~8월 소셜 고객(쿠폰 전)"
    first.loc[first["cohort"].isin(["2026-06", "2026-07", "2026-08"]) & (first["signup_channel"] != "social_ad"),
              "group"] = "6~8월 그 밖의 고객"
    g = first[first["group"].notna()][["member_id", "group", "first_ts", "repurchased"]]
    e = ev.merge(g, on="member_id")
    e["d"] = (e["event_ts"] - e["first_ts"]).dt.total_seconds() / 86400

    # ---------- H1: 첫 구매 전 얼마나 살펴봤나 (첫 구매 전 7일) ----------
    pre = e[(e["d"] < 0) & (e["d"] >= -7)]
    pre_s = pre.groupby("member_id")["session_id"].nunique()
    pre_v = pre[pre["event_type"] == "view_item"].groupby("member_id").size()
    g["pre_sessions"] = g["member_id"].map(pre_s).fillna(0)
    g["pre_views"] = g["member_id"].map(pre_v).fillna(0)

    # ---------- H2·H3: 첫 구매 뒤 30일 행동 (첫 구매 세션 이후) ----------
    post = e[(e["d"] > 0.02) & (e["d"] <= 30)]  # 첫 구매 직후 같은 세션의 기록을 빼려고 약 30분 뒤부터
    vis = post[post["event_type"] == "visit"].groupby("member_id").size()
    cart = post[post["event_type"] == "add_to_cart"].groupby("member_id").size()
    g["revisit30"] = g["member_id"].map(vis).fillna(0) > 0
    g["cart30"] = g["member_id"].map(cart).fillna(0) > 0
    g["cart_no_buy"] = g["cart30"] & ~g["repurchased"]
    v7 = post[(post["event_type"] == "visit") & (post["d"] <= 7)].groupby("member_id").size()
    g["revisit7"] = g["member_id"].map(v7).fillna(0) > 0

    order = ["6~8월 그 밖의 고객", "6~8월 소셜 고객(쿠폰 전)", "9월 쿠폰 없는 고객", "9월 쿠폰 고객"]
    t = g.groupby("group").agg(
        고객수=("member_id", "size"),
        첫구매전_세션=("pre_sessions", "mean"),
        첫구매전_상품보기=("pre_views", "mean"),
        재방문30=("revisit30", "mean"),
        장바구니30=("cart30", "mean"),
        담고안삼=("cart_no_buy", "mean"),
        재구매30=("repurchased", "mean"),
    ).reindex(order)
    for c in ["재방문30", "장바구니30", "담고안삼", "재구매30"]:
        t[c] = (t[c] * 100).round(1)
    t[["첫구매전_세션", "첫구매전_상품보기"]] = t[["첫구매전_세션", "첫구매전_상품보기"]].round(2)
    t.columns = ["고객수", "첫 구매 전 7일 세션 수", "첫 구매 전 7일 상품 보기 수",
                 "30일 안 다시 방문(%)", "30일 안 장바구니 담음(%)", "담았지만 안 삼(%)", "30일 재구매(%)"]
    print("# 행동으로 본 고객 그룹 비교\n")
    print(md(t), "\n")

    # 다시 방문한 사람 중 산 비율
    rv = g[g["revisit30"]].groupby("group")["repurchased"].mean().reindex(order) * 100
    print("### 30일 안에 다시 방문한 고객 중 실제로 산 비율 (%)")
    print(md(rv.round(1).to_frame("재방문자의 구매율(%)")), "\n")

    # ---------- 선행 지표 ----------
    print("# 선행 지표: 첫 구매 후 7일 안 재방문 → 30일 재구매\n")
    li = g.groupby(["group", "revisit7"]).agg(고객수=("member_id", "size"), 재구매=("repurchased", "mean")).reset_index()
    li["재구매"] = (li["재구매"] * 100).round(1)
    p = li.pivot(index="group", columns="revisit7", values=["고객수", "재구매"]).reindex(order)
    p.columns = [f"7일 안 재방문 {'함' if r else '안 함'} {m}" for m, r in p.columns]
    print(md(p), "\n")

    # ---------- 실험 표본 크기 ----------
    print("# 실험 표본 크기 (양측 유의수준 5%, 검정력 80%)\n")
    p0 = g.loc[g["group"] == "9월 쿠폰 고객", "repurchased"].mean()
    rows = [{"기준 재구매율": f"{p0:.1%}", "찾고 싶은 증가폭": f"+{l * 100:.0f}%p",
             "그룹당 필요 인원": n_per_group(p0, l),
             "처치+대조 합계": 2 * n_per_group(p0, l),
             "월 쿠폰 고객 약 1,060명이면": f"약 {2 * n_per_group(p0, l) / 1060:.1f}달"} for l in [0.02, 0.03, 0.05, 0.08]]
    print(md(pd.DataFrame(rows).set_index("찾고 싶은 증가폭")))


if __name__ == "__main__":
    main()
