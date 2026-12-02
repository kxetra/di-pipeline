"""모두마켓 성장 구조를 RARRA 순서(유지 → 활성화 → 추천 → 매출 → 획득)로 진단한다.
마지막에 S곡선과 수용 한계(고객 수 천장)를 추정한다.

정의: input/context.md (유효 주문, member_id, 첫 유효 주문 월 코호트)
관찰이 끝난 기간만 센다: 코호트의 마지막 날 + N일 <= 데이터 끝(10/31 24:00)

실행 (di-pipeline 폴더에서):
  C:/Users/shini/anaconda3/python.exe analysis/rarra_diagnosis.py
"""
import pandas as pd

from cohort_repurchase import DATA, build_cohort, load_valid_orders

DAYS = [30, 60, 90, 120]
BASE_MONTHS = ["2026-06", "2026-07", "2026-08"]  # 캠페인 전 평소


def md(df):
    return df.to_markdown()


def complete(month, days, data_end):
    end = pd.Period(month, "M").end_time
    return end + pd.Timedelta(days=days) <= data_end


def main():
    valid, members, data_end = load_valid_orders()
    first, _ = build_cohort(valid, members, data_end)
    items = pd.read_csv(DATA / "order_items.csv")
    amount = (items["qty"] * items["unit_price"]).groupby(items["order_id"]).sum()
    valid = valid.assign(amount=valid["order_id"].map(amount), month=valid["order_ts"].dt.strftime("%Y-%m"))
    members["signup_ts"] = pd.to_datetime(members["signup_ts"])
    members["month"] = members["signup_ts"].dt.strftime("%Y-%m")
    cohorts = sorted(first["cohort"].unique())

    # 각 주문이 첫 주문에서 며칠 뒤인지
    o = valid.merge(first[["member_id", "first_ts", "order_id", "cohort", "coupon", "signup_channel"]]
                    .rename(columns={"order_id": "first_order"}), on="member_id")
    o["days"] = (o["order_ts"] - o["first_ts"]).dt.total_seconds() / 86400
    later = o[o["order_id"] != o["first_order"]]

    def retention(df_first, label):
        rows = {}
        for c in cohorts:
            g = df_first[df_first["cohort"] == c]
            if g.empty:
                continue
            ids = set(g["member_id"])
            lt = later[later["member_id"].isin(ids)]
            row = {"고객수": len(g)}
            prev = 0
            for d in DAYS:
                if not complete(c, d, data_end):
                    row[f"누적 {d}일"] = row[f"구간 {prev + 1}~{d}일"] = "관찰 중"
                else:
                    row[f"누적 {d}일"] = round(lt[lt["days"] <= d]["member_id"].nunique() / len(g) * 100, 1)
                    w = lt[(lt["days"] > prev) & (lt["days"] <= d)]["member_id"].nunique()
                    row[f"구간 {prev + 1}~{d}일"] = round(w / len(g) * 100, 1)
                prev = d
            rows[c] = row
        t = pd.DataFrame(rows).T
        cols = ["고객수"] + [f"누적 {d}일" for d in DAYS] + [f"구간 {a + 1}~{b}일" for a, b in zip([0] + DAYS, DAYS)]
        print(f"### {label}")
        print(md(t[cols]), "\n")

    # ================= ① 유지 =================
    print("# ① 유지 (Retention) — 첫 구매 뒤 다시 산 고객 비율 (%)\n")
    print("누적 N일 = 첫 구매 후 N일 안에 한 번이라도 다시 산 비율 / 구간 = 그 구간 안에 산 비율\n")
    retention(first, "전체 코호트")
    retention(first[first["coupon"] == "쿠폰 없음"], "쿠폰 없는 고객만")
    retention(first[first["coupon"] == "FALL_FIRST"], "FALL_FIRST 쿠폰 고객만")

    # ================= ② 활성화 =================
    print("# ② 활성화 (Activation)\n")
    m = members.merge(first[["member_id", "first_ts"]], on="member_id", how="left")
    m["days_to_first"] = (m["first_ts"] - m["signup_ts"]).dt.total_seconds() / 86400
    m30 = m[m["signup_ts"] + pd.Timedelta(days=30) <= data_end]  # 30일 관찰이 끝난 가입자
    m30 = m30.assign(conv30=m30["days_to_first"].le(30))
    print("### 가입 경로별 가입 → 30일 안 첫 구매 전환율 (가입 후 30일 관찰이 끝난 가입자, 6/1~10/1 가입)")
    t = m30.groupby("signup_channel").agg(가입자=("member_id", "size"), 전환=("conv30", "sum"))
    t["전환율(%)"] = (t["전환"] / t["가입자"] * 100).round(1)
    t["첫 구매까지 중앙값(일)"] = m30[m30["conv30"]].groupby("signup_channel")["days_to_first"].median().round(1)
    print(md(t), "\n")

    print("### 가입 월 × 가입 경로별 30일 안 첫 구매 전환율 (%)")
    p = m30.pivot_table(index="month", columns="signup_channel", values="conv30", aggfunc="mean") * 100
    print(md(p.round(1)), "\n")

    ev = pd.read_csv(DATA / "events.csv")
    ev["month"] = ev["event_ts"].str[:7]
    steps = ["visit", "view_item", "add_to_cart", "begin_checkout", "purchase"]
    print("### 웹 퍼널: 방문 세션 중 각 단계까지 간 세션 비율 (%) — 유입 채널별, 6~10월")
    s = ev.groupby(["channel", "event_type"])["session_id"].nunique().unstack()[steps]
    fun = (s.div(s["visit"], axis=0) * 100).round(1)
    fun.insert(0, "방문 세션", s["visit"])
    print(md(fun), "\n")
    print("### 웹 퍼널: 단계에서 다음 단계로 넘어간 비율 (%) — 전체")
    tot = ev.groupby("event_type")["session_id"].nunique()[steps]
    print(md(pd.DataFrame({"세션": tot, "앞 단계 대비(%)": (tot / tot.shift(1) * 100).round(1)})), "\n")
    print("### 소셜 광고 유입 세션의 방문 → 구매 비율 (%) — 월별")
    sm = ev[ev["channel"] == "social_ad"].groupby(["month", "event_type"])["session_id"].nunique().unstack()
    print(md((sm["purchase"] / sm["visit"] * 100).round(1).to_frame("방문→구매(%)")), "\n")

    # ================= ③ 추천 =================
    print("# ③ 추천 (Referral)\n")
    share = pd.crosstab(members["month"], members["signup_channel"], normalize="index")["referral"] * 100
    buy_share = pd.crosstab(first["cohort"], first["signup_channel"], normalize="index")["referral"] * 100
    print(md(pd.DataFrame({"가입자 중 referral(%)": share.round(1), "신규 구매 고객 중 referral(%)": buy_share.round(1)})), "\n")
    done = first[first["cohort"].isin([c for c in cohorts if complete(c, 30, data_end)])]
    t = done.groupby("signup_channel").agg(고객수=("member_id", "size"), 재구매=("repurchased", "sum"))
    t["30일 재구매율(%)"] = (t["재구매"] / t["고객수"] * 100).round(1)
    print("### 가입 경로별 30일 재구매율 (6~9월 코호트 합계)")
    print(md(t), "\n")

    # ================= ④ 매출 =================
    print("# ④ 매출 (Revenue)\n")
    w30 = o[o["days"] <= 30]
    rev = w30.groupby("cohort").agg(매출=("amount", "sum"))
    rev["고객수"] = first.groupby("cohort").size()
    rev["1인당 첫 30일 매출(원)"] = (rev["매출"] / rev["고객수"]).round(0)
    first_rev = o[o["order_id"] == o["first_order"]].groupby("cohort")["amount"].sum()
    rev["그중 재구매 매출 비중(%)"] = ((rev["매출"] - first_rev) / rev["매출"] * 100).round(1)
    rev = rev.loc[[c for c in cohorts if complete(c, 30, data_end)]]
    print("### 코호트별 1인당 첫 30일 순매출 (첫 주문 + 30일 안 재구매)")
    print(md(rev[["고객수", "1인당 첫 30일 매출(원)", "그중 재구매 매출 비중(%)"]]), "\n")

    valid["is_first"] = valid["order_id"].isin(first["order_id"])
    mr = valid.groupby("month").agg(순매출=("amount", "sum"))
    mr["재구매 주문 매출 비중(%)"] = (valid[~valid["is_first"]].groupby("month")["amount"].sum() / mr["순매출"] * 100).round(1)
    print("### 월별 순매출과 그중 재구매 고객이 낸 매출 비중")
    print(md(mr), "\n")

    # ================= ⑤ 획득 =================
    print("# ⑤ 획득 (Acquisition)\n")
    print(md(pd.crosstab(members["month"], members["signup_channel"], margins=True, margins_name="합계")), "\n")

    # ================= ⑥ S곡선과 수용 한계 =================
    print("# ⑥ S곡선과 수용 한계\n")
    active = valid.groupby("month")["member_id"].nunique()
    new = first.groupby("cohort").size()
    months = sorted(active.index)
    ret = {}
    for prev, cur in zip(months, months[1:]):
        returning = active[cur] - new[cur]  # 이번 달 산 사람 중 신규가 아닌 사람
        ret[cur] = returning / active[prev]
    t = pd.DataFrame({"월 활성 고객(그 달 1건 이상 산 회원)": active, "신규": new,
                      "재방문(신규 아님)": active - new,
                      "재방문율 r (= 재방문 ÷ 지난달 활성)": pd.Series(ret).round(3)})
    t["누적 구매 고객"] = new.cumsum()
    print(md(t), "\n")

    rs = pd.Series(ret)
    base_new = new[BASE_MONTHS].mean()
    print("### 고객 수 천장 추정: 활성 고객 = 신규 + r × 지난달 활성 → 멈추는 높이 K = 신규 ÷ (1 − r)")
    rows = []
    for name, r in [("가장 낮은 r", rs.min()), ("평균 r", rs.mean()), ("가장 높은 r", rs.max()),
                    ("캠페인 전 평균 r (7·8월)", rs[["2026-07", "2026-08"]].mean())]:
        rows.append({"가정": name, "r": round(r, 3), "월 이탈률 (1−r)": round(1 - r, 3),
                     "월 신규 767명(평소)일 때 천장": round(base_new / (1 - r)),
                     "월 신규 1,835명(9월 수준)일 때 천장": round(new["2026-09"] / (1 - r))})
    print(md(pd.DataFrame(rows).set_index("가정")), "\n")
    print(f"참고: 평소 월 신규 = 6~8월 평균 {base_new:.1f}명. 데이터 끝 {data_end:%Y-%m-%d}")


if __name__ == "__main__":
    main()
