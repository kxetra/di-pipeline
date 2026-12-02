"""metrics.json과 checks.json을 읽어 대시보드, 글 화면, 숫자표를 만든다. 숫자를 손으로 적지 않는다.

outputs/dashboard.html        마케팅팀장용 (비교할 달을 고르면 화면이 바뀐다)
outputs/dashboard_2.html      고객관리 담당자용
outputs/dashboard_owner.html  책임자용 (작업 절차·파이프라인 상태·코드 해설)
outputs/dashboard_memo.html   마케팅팀장 메모 화면 (outputs/memo.md 원문에서)
outputs/dashboard_changes.html 고친 내역 화면 (outputs/changes.md 원문에서)
outputs/numbers.md            최신 비교의 핵심 숫자표 (메모·답안을 쓸 때 참고)
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config  # noqa: E402

TEMPLATES = Path(__file__).resolve().parent / "templates"
NOTICE = "<!-- 자동 생성 파일: 직접 고치지 말 것. analysis/templates/ 를 고치고 python run_pipeline.py 로 다시 만든다. -->\n"


def build_html(name, out, data, checks):
    html = (TEMPLATES / name).read_text(encoding="utf-8")
    html = html.replace("__DATA__", json.dumps(data, ensure_ascii=False)).replace("__CHECKS__", json.dumps(checks, ensure_ascii=False))
    (config.OUTPUT_DIR / out).write_text(NOTICE + html, encoding="utf-8")


def numbers_md(data):
    m = data["meta"]
    b = data["blocks"][m["latest"]]
    T, B = m["latest"], m["default_base"]
    c, cp = b["cohort"], b["coupon"]["target"]
    eco = b["economics"] or {}
    exp = eco.get("experiment") or {}
    rows = [
        ("30일 재구매율", f"{B} {c['base']['rate']}% ({c['base']['n']:,}명) → {T} {c['target']['rate']}% ({c['target']['n']:,}명), {c['diff_pp']:+.1f}%p"),
        ("쿠폰 고객 비중", f"{T} {b['coupon_share']['target']}% ({cp['coupon']['n']:,}명)"),
        ("재구매율: 쿠폰 / 쿠폰 없음", f"{cp['coupon']['rate']}% / {cp['none']['rate']}%"),
        ("구성 보정 (쿠폰 / 가입 경로 기준)", f"{b['adjusted']['by_coupon']}% / {b['adjusted']['by_channel']}%"),
        ("캠페인 전 소셜 고객 재구매율", f"{b['baseline_channel']['social_ad']['rate']}%"),
        ("평소보다 더 온 신규 고객", f"{b['incremental_new']}명 (평소 월 {b['baseline_new_avg']}명)"),
        ("쿠폰 고객 1인당 광고비 손익분기", ", ".join(f"이익률 {k}% {v:,}원" for k, v in (eco.get("breakeven_ad_cost") or {}).items())),
        ("적립금 본전선", f"+{exp.get('breakeven_pp')}%p (재구매율 {exp.get('breakeven_rate')}%)" if exp else "-"),
    ]
    lines = [f"# 핵심 숫자표 ({B} → {T})", "", f"> 자동 생성 {m['generated_at']} · 데이터 {m['data_start']} ~ {m['data_end']} · 직접 고치지 말 것", "",
             "| 항목 | 값 |", "|---|---|"] + [f"| {k} | {v} |" for k, v in rows]
    (config.OUTPUT_DIR / "numbers.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def code_payload():
    """코드 파일과 해설을 묶는다. 해설의 줄 번호는 anchor 글자를 코드에서 찾아 자동으로 매긴다."""
    from code_notes import FILES
    out = []
    for f in FILES:
        text = (config.ROOT / f["file"]).read_text(encoding="utf-8").rstrip("\n")
        lines = text.split("\n")
        notes = []
        for n in f["notes"]:
            hit = [i + 1 for i, line in enumerate(lines) if n["anchor"] in line]
            if not hit:
                raise ValueError(f"code_notes 해설의 anchor를 {f['file']}에서 찾지 못했다: {n['anchor']}")
            notes.append({**{k: v for k, v in n.items() if k != "anchor"}, "line": hit[0], "span": n.get("span", 1)})
        out.append({"file": f["file"], "title": f["title"], "summary": f["summary"], "text": text, "notes": notes})
    return out


def build_owner(data, checks):
    from code_notes import LITERACY
    html = (TEMPLATES / "owner.html").read_text(encoding="utf-8")
    nm = config.OUTPUT_DIR / "rerun_test.md"
    rep = {"__DATA__": data, "__CHECKS__": checks, "__CODE__": code_payload(), "__LIT__": LITERACY,
           "__NEXT__": nm.read_text(encoding="utf-8") if nm.exists() else "아직 재실행 시험 기록이 없다."}
    enc = {k: json.dumps(v, ensure_ascii=False).replace("</", "<\\/") for k, v in rep.items()}
    # 한 번에 바꾼다: 끼워 넣은 코드 본문 안의 자리표시 글자까지 다시 바뀌지 않게
    html = re.sub("|".join(map(re.escape, enc)), lambda m: enc[m.group(0)], html)
    (config.OUTPUT_DIR / "dashboard_owner.html").write_text(NOTICE + html, encoding="utf-8")


# 글 화면의 색 구성: 메모는 마케팅 대시보드와 같은 청록, 고친 내역은 책임자 대시보드와 같은 라벤더
THEME_TEAL = "--d:#16454A;--m:#2E7D78;--a:#C23B6B;--l:#EAF4F1;--line:#DCE6E3;--bg:#F6F7F4;--ink:#16201F;--ink2:#4A5857"
THEME_LAVENDER = "--d:#262A36;--m:#5B3FB0;--a:#A58BEA;--l:#F1ECFD;--line:#D9DCE5;--bg:#F4F5F8;--ink:#1B1D26;--ink2:#5E6478"


def build_doc(src, out, kicker, head, right, theme):
    """마크다운 원문(메모, 고친 내역)을 읽기 좋은 화면으로 만든다. 원문이 기준본이고 화면은 원문을 따라온다."""
    path = config.OUTPUT_DIR / src
    if not path.exists():
        return
    rep = {"__TITLE__": head, "__KICKER__": kicker, "__HEAD__": head, "__RIGHT__": right, "__SRC__": f"outputs/{src}", "__THEME__": theme,
           "__MD__": json.dumps(path.read_text(encoding="utf-8"), ensure_ascii=False).replace("</", "<\\/")}
    html = (TEMPLATES / "doc.html").read_text(encoding="utf-8")
    html = re.sub("|".join(map(re.escape, rep)), lambda m: rep[m.group(0)], html)
    (config.OUTPUT_DIR / out).write_text(NOTICE + html, encoding="utf-8")


def main():
    data = json.loads((config.OUTPUT_DIR / "metrics.json").read_text(encoding="utf-8"))
    checks = json.loads((config.OUTPUT_DIR / "checks.json").read_text(encoding="utf-8"))
    build_html("marketing.html", "dashboard.html", data, checks)
    build_html("crm.html", "dashboard_2.html", data, checks)
    build_owner(data, checks)
    build_doc("memo.md", "dashboard_memo.html", "업무 메모 · 수신 마케팅팀장", "FALL_FIRST 캠페인 운영 제안 메모", "작성일 2026년 12월 2일", THEME_TEAL)
    build_doc("changes.md", "dashboard_changes.html", "책임자 확인용 · 무엇을 고쳤나", "12월 2일 초안에서 파이프라인판으로 고친 내역", "정리일 2026년 12월 3일", THEME_LAVENDER)
    numbers_md(data)
    print("대시보드 5개(dashboard 마케팅팀장, dashboard_2 고객관리, dashboard_owner 책임자, dashboard_memo 메모, dashboard_changes 고친 내역)와 numbers.md를 만들었다")


if __name__ == "__main__":
    main()
