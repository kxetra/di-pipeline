"""모든 숫자를 계산해 outputs/metrics.json 하나로 낸다.

관찰이 끝난 코호트마다 '지난달 vs 이번 달' 비교 묶음(block)을 만든다.
대시보드는 이 파일만 읽어 그리므로, 새 데이터를 넣고 다시 돌리면 화면이 저절로 바뀐다.
"""
import json
import math
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import definitions as D  # noqa: E402
from definitions import config  # noqa: E402

CHANNELS = ["organic", "search_ad", "referral", "social_ad"]


def r1(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(float(x), 1)


def rate(df, col="rep"):
    n = int(len(df))
    k = int(df[col].sum()) if n else 0
    return {"n": n, "rep": k, "rate": r1(k / n * 100) if n else None}


def revisit_flags(members_df, days):
    """첫 구매 뒤 (약 30분 뒤부터) days일 안에 웹 방문이 있었나."""
    ev = D.tables()[4]
    ev = ev[ev["member_id"].notna() & (ev["event_type"] == "visit")]
    e = ev.merge(members_df[["member_id", "first_ts"]], on="member_id")
    d = (e["event_ts"] - e["first_ts"]).dt.total_seconds() / 86400
    hit = set(e.loc[(d > 0.02) & (d <= days), "member_id"])
    return members_df["member_id"].isin(hit)


def mix_adjusted(f_base, f_target, col):
    rt = f_target.groupby(col)["rep"].mean() * 100
    w = f_base[col].value_counts(normalize=True)
    common = list(rt.index.intersection(w.index))
    if not common:
        return None
    rt, w = rt.reindex(common), w.reindex(common)
    return r1((rt * w).sum() / w.sum())


def block(base, target):
    f = D.first_orders()
    fb, ft = f[f["cohort"] == base], f[f["cohort"] == target]
    baseline = D.baseline_months(target)
    fbl = f[f["cohort"].isin(baseline)]
    code = ", ".join(D.campaign_codes()) or None

    out = {"base": base, "target": target, "baseline_months": baseline, "campaign": code}
    out["cohort"] = {"base": rate(fb), "target": rate(ft)}
    bt, tt = out["cohort"]["base"]["rate"], out["cohort"]["target"]["rate"]
    out["cohort"]["diff_pp"] = r1(tt - bt) if bt is not None and tt is not None else None

    out["coupon"] = {m: {"coupon": rate(x[x["coupon"]]), "none": rate(x[~x["coupon"]])} for m, x in [("base", fb), ("target", ft)]}
    out["coupon_share"] = {m: r1(x["coupon"].mean() * 100) if len(x) else None for m, x in [("base", fb), ("target", ft)]}

    out["channel"] = {ch: {"base": rate(fb[fb["signup_channel"] == ch]), "target": rate(ft[ft["signup_channel"] == ch])} for ch in CHANNELS}
    out["channel_mix"] = {m: {ch: r1((x["signup_channel"] == ch).mean() * 100) for ch in CHANNELS} for m, x in [("base", fb), ("target", ft)]}

    out["target_social_nocoupon"] = rate(ft[(ft["signup_channel"] == "social_ad") & ~ft["coupon"]])
    out["adjusted"] = {"by_coupon": mix_adjusted(fb, ft, "coupon"), "by_channel": mix_adjusted(fb, ft, "signup_channel")}

    # 캠페인 전 '평소' 고객층 (가입 경로별 30일 재구매, 60일 매출)
    long_ok = [c for c in baseline if D.cohort_complete(c, config.LONG_WINDOW_DAYS)]
    fl = f[f["cohort"].isin(long_ok)]
    v = D.valid_orders()
    rev = {}
    if len(fl):
        o = v.merge(fl[["member_id", "first_ts"]], on="member_id")
        o = o[o["order_ts"] <= o["first_ts"] + pd.Timedelta(days=config.LONG_WINDOW_DAYS)]
        per = o.groupby("member_id")["amount"].sum()
        rev = {ch: int(round(per.reindex(fl.loc[fl["signup_channel"] == ch, "member_id"]).mean())) for ch in CHANNELS}
    out["baseline_channel"] = {ch: {**rate(fbl[fbl["signup_channel"] == ch]), "rev_long": rev.get(ch)} for ch in CHANNELS}
    out["baseline_n"] = int(len(fbl))
    out["baseline_new_avg"] = r1(f[f["cohort"].isin(baseline)].groupby("cohort").size().mean()) if baseline else None
    out["incremental_new"] = r1(len(ft) - out["baseline_new_avg"]) if out["baseline_new_avg"] else None

    # 행동: 재방문
    groups = {
        "target_coupon": ft[ft["coupon"]], "target_none": ft[~ft["coupon"]],
        "baseline_social": fbl[fbl["signup_channel"] == "social_ad"], "baseline_other": fbl[fbl["signup_channel"] != "social_ad"],
    }
    beh = {}
    for k, g in groups.items():
        if not len(g):
            beh[k] = None
            continue
        g = g.assign(rv30=revisit_flags(g, config.WINDOW_DAYS).values, rv7=revisit_flags(g, config.REVISIT_DAYS).values)
        yes, no = g[g["rv7"]], g[~g["rv7"]]
        beh[k] = {"n": int(len(g)), "revisit30": r1(g["rv30"].mean() * 100), "rep30": r1(g["rep"].mean() * 100),
                  "rv7_yes": rate(yes), "rv7_no": rate(no), "rv7_rate": r1(g["rv7"].mean() * 100)}
    out["behavior"] = beh

    # 단위 경제 (이번 달 쿠폰 고객)
    cp = ft[ft["coupon"]]
    disc = D.discount_rate()
    out["discount_rate"] = disc
    if len(cp):
        cum = v[v["member_id"].isin(cp["member_id"])].groupby("member_id")["amount"].sum()
        first_avg = cp["first_amt"].mean()
        cum_avg = cum.reindex(cp["member_id"]).mean()
        list_price = first_avg / (1 - disc) if disc < 1 else first_avg
        discount_amt = list_price - first_avg
        later = cum_avg - first_avg
        be = {f"{int(m*100)}": int(round(list_price * m - discount_amt + later * m)) for m in config.MARGIN_SCENARIOS}
        sec = cp.loc[cp["rep"], "second_amt"]
        V = float(sec.mean()) if len(sec) else None
        r0 = cp["rep"].mean()
        n = len(cp)
        exp = None
        if V:
            vm = V * config.MARGIN
            c = config.REWARD_AMOUNT
            lift_be = r0 * vm / (vm - c) - r0 if vm > c else None
            rows = []
            for lift in ([lift_be] if lift_be is not None else []) + config.LIFT_SCENARIOS:
                r = r0 + lift
                rows.append({"lift_pp": r1(lift * 100), "cost": int(round(n * r * c)), "gain": int(round(n * lift * vm)),
                             "net": int(round(n * (lift * vm - c * r)))})
            vm20 = V * min(config.MARGIN_SCENARIOS)
            rej = r0 * vm20 / (vm20 - config.REWARD_REJECTED) - r0 if vm20 > config.REWARD_REJECTED else None
            exp = {"second_avg": int(round(V)), "second_median": int(round(sec.median())), "breakeven_pp": r1(lift_be * 100) if lift_be is not None else None,
                   "breakeven_rate": r1((r0 + lift_be) * 100) if lift_be is not None else None, "rows": rows,
                   "rejected_pp_at_min_margin": r1(rej * 100) if rej is not None else None}
        out["economics"] = {"n": int(n), "first_avg": int(round(first_avg)), "list_price": int(round(list_price)), "discount_amt": int(round(discount_amt)),
                            "later_avg": int(round(later)), "cum_avg": int(round(cum_avg)), "breakeven_ad_cost": be, "experiment": exp}
        p0 = r0
        out["sample_size"] = [{"lift_pp": int(l * 100), "per_group": math.ceil((config.ALPHA_Z + config.POWER_Z) ** 2 * (p0 * (1 - p0) + (p0 + l) * (1 - p0 - l)) / l ** 2)}
                              for l in [0.02, 0.03, 0.05, 0.08]]
        out["crm"] = {"coupon_n": int(n), "not_revisited_7d": beh["target_coupon"]["rv7_no"]["n"] if beh.get("target_coupon") else None,
                      "first_cat_mix": {k: r1(x) for k, x in (cp["first_cat"].value_counts(normalize=True) * 100).items()}}
    else:
        out["economics"] = None
        out["sample_size"] = None
        out["crm"] = None

    # 두 번째 구매 시점 (평소 고객)
    sec_b = fbl[fbl["days_to_2nd"].notna()]
    if len(sec_b):
        bins = [0, 7, 14, 30, 60, 90, 10_000]
        labels = ["1~7일", "8~14일", "15~30일", "31~60일", "61~90일", "91일~"]
        dist = pd.cut(sec_b["days_to_2nd"], bins=bins, labels=labels).value_counts(normalize=True).reindex(labels) * 100
        out["timing"] = {"dist": {k: r1(x) for k, x in dist.items()},
                         "within_14": r1((sec_b["days_to_2nd"] <= 14).mean() * 100),
                         "within_30": r1((sec_b["days_to_2nd"] <= 30).mean() * 100),
                         "median_by_cat": {k: r1(x) for k, x in sec_b.groupby("first_cat")["days_to_2nd"].median().sort_values().items()}}
    else:
        out["timing"] = None
    return out


def global_view():
    f = D.first_orders()
    v = D.valid_orders()
    done = D.complete_cohorts()
    trend = [{"cohort": c, **rate(f[f["cohort"] == c])} for c in done]
    active = v.groupby("month")["member_id"].nunique()
    new = f.groupby("cohort").size()
    months = sorted(active.index)
    act = []
    for i, m in enumerate(months):
        r = None
        if i:
            r = round((active[m] - new.get(m, 0)) / active[months[i - 1]], 3)
        act.append({"month": m, "active": int(active[m]), "new": int(new.get(m, 0)), "r": r})
    rs = [a["r"] for a in act if a["r"] is not None]
    base_new = None
    start = D.campaign_start_month()
    pre = [c for c in done if start is None or c < start]
    if pre:
        base_new = float(new[pre].mean())
    ceiling = {"low": int(round(base_new / (1 - min(rs)))), "high": int(round(base_new / (1 - max(rs))))} if base_new and rs else None
    signup = D.tables()[3].assign(month=lambda d: d["signup_ts"].dt.strftime("%Y-%m"))
    sg = pd.crosstab(signup["month"], signup["signup_channel"]).reindex(columns=CHANNELS, fill_value=0)
    return {"trend": trend, "active": act, "ceiling": ceiling,
            "signups": {"months": list(sg.index), **{ch: [int(x) for x in sg[ch]] for ch in CHANNELS}}}


def build():
    import datetime as dt
    from commentary import COMMENTARY  # noqa: E402
    done = D.complete_cohorts()
    blocks = {}
    for b, t in zip(done, done[1:]):
        blk = block(b, t)
        c = COMMENTARY.get(t)
        blk["commentary"] = c(blk) if c else None
        blocks[t] = blk
    base, target = D.comparison_months()
    v = D.valid_orders()
    meta = {"data_start": str(v["order_ts"].min().date()), "data_end": str((D.data_end() - pd.Timedelta(days=1)).date()),
            "latest": target, "default_base": base, "campaign_codes": D.campaign_codes(), "campaign_start": D.campaign_start_month(),
            "margin": config.MARGIN, "reward": config.REWARD_AMOUNT, "window_days": config.WINDOW_DAYS,
            "generated_at": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), "generated_date": dt.date.today().isoformat()}
    return {"meta": meta, "global": global_view(), "blocks": blocks}


def main():
    data = build()
    config.OUTPUT_DIR.mkdir(exist_ok=True)
    (config.OUTPUT_DIR / "metrics.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    m = data["meta"]
    print(f"metrics.json: 데이터 {m['data_start']} ~ {m['data_end']}, 비교 묶음 {list(data['blocks'])}, 최신 {m['default_base']} → {m['latest']}")
    return data


if __name__ == "__main__":
    main()
