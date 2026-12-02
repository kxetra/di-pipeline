"""자동 점검 — 파이프라인이 낸 숫자를 믿어도 되는지 확인하고 outputs/checks.json에 남긴다.

1. 다른 방법으로 다시 세기: pandas가 아닌 csv 모듈로 처음부터 다시 세어 metrics.json과 맞춘다
2. 부분의 합 = 전체
3. 해석이 이번 비교 달의 것인가 (아니면 "해석 갱신 필요")
4. 메모의 숫자가 계산 결과에 있는가 (메모가 이번 달 것일 때)
상태: pass(통과) / warn(사람이 확인할 것) / fail(멈춤)
"""
import csv
import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config  # noqa: E402


def rows(name):
    with open(config.DATA_DIR / f"{name}.csv", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def recount():
    """csv 모듈로 코호트별 고객 수와 30일 재구매 수를 다시 센다."""
    orders, customers = rows("orders"), rows("customers")
    mem = {r["customer_id"]: r["member_id"] for r in customers}
    off = {r["ref_order_id"] for r in orders if r["order_id"].startswith("C")}
    by = defaultdict(list)
    for r in orders:
        if r["status"] == "canceled" or r["order_id"].startswith("C") or r["order_id"] in off:
            continue
        by[mem[r["customer_id"]]].append((datetime.fromisoformat(r["order_ts"]), r["campaign_code"]))
    out = defaultdict(lambda: {"n": 0, "rep": 0, "coupon": 0})
    w = timedelta(days=config.WINDOW_DAYS)
    for L in by.values():
        L.sort()
        t0, camp = L[0]
        k = out[t0.strftime("%Y-%m")]
        k["n"] += 1
        k["rep"] += any(t0 < t <= t0 + w for t, _ in L[1:])
        k["coupon"] += bool(camp)
    return out


def numbers_in(text):
    """검사할 숫자: 소수점이 있거나, %·%p가 붙었거나, 100 이상인 수."""
    found = []
    text = re.sub(r"(Opus|Sonnet|Haiku|Fable)\s*[\d.]+", "", text)  # 모델 이름은 숫자가 아니다
    for m in re.finditer(r"(\d[\d,]*(?:\.\d+)?)\s*(%p|%)?", text):
        raw, unit = m.group(1), m.group(2)
        v = float(raw.replace(",", ""))
        if "." in raw or unit or v >= 100:
            found.append((raw + (unit or ""), v))
    return found


def allowed_values(block):
    vals = set()

    def walk(x):
        if isinstance(x, dict):
            for y in x.values():
                walk(y)
        elif isinstance(x, list):
            for y in x:
                walk(y)
        elif isinstance(x, (int, float)) and not isinstance(x, bool):
            for v in (x, round(x), round(x, 1), abs(x), round(x / 10000), x * 100):
                vals.add(round(float(v), 1))
    walk(block)
    for c in [config.REWARD_AMOUNT, config.REWARD_REJECTED, config.MARGIN * 100, 2026, 20, 30, 40, 14]:
        vals.add(float(c))
    return vals


def main():
    m = json.loads((config.OUTPUT_DIR / "metrics.json").read_text(encoding="utf-8"))
    latest = m["meta"]["latest"]
    blk = m["blocks"][latest]
    res = []

    rc = recount()
    for side in ["base", "target"]:
        month = blk[side] if side == "base" else latest
        mine, ref = blk["cohort"][side], rc[month]
        ok = mine["n"] == ref["n"] and mine["rep"] == ref["rep"]
        res.append({"name": f"다시 세기: {month} 코호트 고객 수·30일 재구매", "status": "pass" if ok else "fail",
                    "detail": f"파이프라인 {mine['n']}명·{mine['rep']}명 / 다른 방법 {ref['n']}명·{ref['rep']}명"})
    cp = blk["coupon"]["target"]
    ok = cp["coupon"]["n"] == rc[latest]["coupon"]
    res.append({"name": f"다시 세기: {latest} 쿠폰 고객 수", "status": "pass" if ok else "fail",
                "detail": f"파이프라인 {cp['coupon']['n']}명 / 다른 방법 {rc[latest]['coupon']}명"})

    for side in ["base", "target"]:
        tot = blk["cohort"][side]["n"]
        c = blk["coupon"][side]
        s1 = c["coupon"]["n"] + c["none"]["n"]
        s2 = sum(blk["channel"][ch][side]["n"] for ch in blk["channel"])
        ok = s1 == tot and s2 == tot
        res.append({"name": f"부분의 합: {blk[side] if side == 'base' else latest} 쿠폰·가입 경로 합 = 전체", "status": "pass" if ok else "fail",
                    "detail": f"전체 {tot} / 쿠폰 합 {s1} / 경로 합 {s2}"})

    has_c = blk.get("commentary") is not None
    res.append({"name": f"해석: {latest} 비교의 해석이 있는가", "status": "pass" if has_c else "warn",
                "detail": "분석가 해석 있음" if has_c else "해석 갱신 필요 — analysis/commentary.py에 이번 달 해석을 써야 한다. 숫자는 최신이다"})

    memo = config.OUTPUT_DIR / "memo.md"
    if memo.exists() and has_c:
        allowed = allowed_values(blk) | allowed_values(m["global"])
        bad = [raw for raw, v in numbers_in(memo.read_text(encoding="utf-8")) if round(v, 1) not in allowed]
        res.append({"name": "메모 숫자 = 계산 결과", "status": "pass" if not bad else "warn",
                    "detail": "메모의 숫자가 모두 계산 결과에 있음" if not bad else f"계산 결과에서 찾지 못한 숫자: {', '.join(sorted(set(bad)))}"})
    elif memo.exists():
        res.append({"name": "메모 숫자 = 계산 결과", "status": "warn", "detail": "메모가 지난 비교 달 기준이다 — 메모 갱신 필요"})

    status = "fail" if any(r["status"] == "fail" for r in res) else "warn" if any(r["status"] == "warn" for r in res) else "pass"
    out = {"status": status, "checked_at": datetime.now().strftime("%Y-%m-%d %H:%M"), "items": res}
    (config.OUTPUT_DIR / "checks.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in res:
        print(f"[{ {'pass': '통과', 'warn': '확인', 'fail': '실패'}[r['status']] }] {r['name']} — {r['detail']}")
    return out


if __name__ == "__main__":
    main()
