"""대시보드·메모 화면을 PDF로 내보내고, 웹에서 바로 여는 목차를 만든다.

전체 지도: run_pipeline.py가 outputs/에 화면(HTML)을 만든 뒤, 이 스크립트가 세 가지를 만든다.
  1) outputs/pdf/<화면 이름>.pdf  화면마다 PDF 하나
  2) index.html                  깃허브 페이지 첫 화면 (화면·PDF로 가는 목차)
  3) README.md의 "대시보드 보기" 표 (표시 줄 사이만 다시 쓴다)
결론: `python export_pdf.py` 한 줄이면 세 가지가 화면과 같아진다.
       제목은 각 화면의 <title>에서 읽으므로 손으로 옮겨 적지 않는다.

방법: Microsoft Edge의 헤드리스(화면 없이 실행) 인쇄 기능을 쓴다. 추가 설치가 필요 없다.
"""
from pathlib import Path
import html as htmllib
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "outputs"
PDF_DIR = OUT / "pdf"
SITE = "https://kxetra.github.io/di-pipeline/"   # 깃허브 페이지 주소 (저장소 설정 → Pages)

# 누가 보는 화면인지. 제목은 화면에서 읽고, 독자만 여기 한 곳에 적는다.
AUDIENCE = {
    "dashboard.html": "마케팅팀장용 대시보드",
    "dashboard_2.html": "고객관리 담당자용 대시보드",
    "dashboard_owner.html": "책임자용 대시보드 (작업 절차·파이프라인·코드 읽기)",
    "dashboard_memo.html": "업무 메모",
    "dashboard_changes.html": "고친 내역",
}

EDGE_CANDIDATES = [
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
]

# PDF로 옮길 때만 덧붙이는 인쇄 규칙. 화면(HTML) 파일은 바꾸지 않는다.
# 카드·차트·표가 쪽 경계에서 반으로 잘리지 않게 하고, 배경색(띠·블록)을 그대로 인쇄한다.
PRINT_CSS = """
<style id="export-pdf-print">
@page { size: A4; margin: 10mm; }
@media print {
  * { -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important; }
  .panel, .kpi, .chart, .card, .step, .out, .note, .q, .sec, .paper > *,
  figure, table, tr, pre, blockquote, svg, canvas, img { break-inside: avoid; page-break-inside: avoid; }
  pre, code, .ln { white-space: pre-wrap !important; word-break: break-all; }
  .code, .notes, pre { max-height: none !important; overflow: visible !important; }
  h1, h2, h3, h4, .ttl, .band, .h, .fno { break-after: avoid; page-break-after: avoid; }
}
</style>
"""


def find_edge() -> Path:
    for p in EDGE_CANDIDATES:
        if p.exists():
            return p
    sys.exit("Microsoft Edge를 찾지 못했다. EDGE_CANDIDATES에 경로를 더한다.")


def title_of(page: Path) -> str:
    m = re.search(r"<title>(.*?)</title>", page.read_text(encoding="utf-8"), re.S)
    return htmllib.unescape(m.group(1).strip()) if m else page.stem


def export_pdf(edge: Path, page: Path, pdf: Path) -> None:
    text = page.read_text(encoding="utf-8").replace("</head>", PRINT_CSS + "</head>", 1)
    tmp = page.with_name("_print_" + page.name)   # 같은 폴더에 두어야 상대 경로 자료가 열린다
    tmp.write_text(text, encoding="utf-8")
    try:
        subprocess.run(
            [str(edge), "--headless", "--disable-gpu",
             "--no-pdf-header-footer",          # 인쇄 머리글·바닥글(날짜·주소) 빼기
             "--virtual-time-budget=8000",      # 차트 그리는 시간을 기다린다
             f"--print-to-pdf={pdf}", tmp.as_uri()],
            check=True, capture_output=True,
        )
    finally:
        tmp.unlink(missing_ok=True)


def write_index(rows: list[dict]) -> None:
    cards = "\n".join(
        f'<a class="card" href="outputs/{r["file"]}"><span class="who">{htmllib.escape(r["who"])}</span>'
        f'<b>{htmllib.escape(r["title"])}</b><span class="pdf" '
        f'onclick="event.preventDefault();location.href=\'outputs/pdf/{r["pdf"]}\'">PDF로 보기</span></a>'
        for r in rows
    )
    page = f"""<!-- 자동 생성 파일: 직접 고치지 말 것. python export_pdf.py 로 다시 만든다. -->
<!DOCTYPE html>
<html lang="ko"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>재구매 분석 파이프라인 · 대시보드 목차</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.min.css">
<style>
body{{margin:0;font-family:'Pretendard','Malgun Gothic',sans-serif;background:#F6F5FA;color:#1E1B2E}}
.wrap{{max-width:900px;margin:0 auto;padding:32px 20px}}
.band{{background:linear-gradient(90deg,#3B1F6E,#6A3FA0);color:#fff;border-radius:14px;padding:22px 24px}}
.band h1{{margin:0 0 6px;font-size:22px}} .band p{{margin:0;font-size:14px;opacity:.95}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:14px;margin-top:18px}}
.card{{display:flex;flex-direction:column;gap:8px;background:#fff;border:1px solid #DDD6EC;border-radius:12px;padding:16px 18px;text-decoration:none;color:#1E1B2E}}
.card:hover{{border-color:#A64CB8}}
.who{{font-size:13px;color:#6A3FA0;font-weight:700}} .card b{{font-size:16px}}
.pdf{{align-self:flex-start;font-size:13px;color:#fff;background:#A64CB8;border-radius:6px;padding:3px 10px;cursor:pointer}}
.foot{{margin-top:18px;font-size:13px;color:#3F3A52}}
</style></head><body><div class="wrap">
<div class="band"><h1>재구매 분석 파이프라인 · 대시보드 목차</h1>
<p>AI 데이터 인텔리전스 · 작성자 박근아. 카드를 누르면 화면이, "PDF로 보기"를 누르면 PDF가 열립니다.</p></div>
<div class="grid">
{cards}
</div>
<p class="foot">새 데이터가 들어오면 <b>python run_pipeline.py</b> → <b>python export_pdf.py</b> 순서로 화면·PDF·이 목차가 다시 만들어집니다.</p>
</div></body></html>
"""
    (ROOT / "index.html").write_text(page, encoding="utf-8")


def write_readme(rows: list[dict], readme: Path, prefix: str) -> None:
    """README의 표시 줄 사이를 다시 쓴다. prefix는 그 README에서 outputs/까지의 상대 경로."""
    lines = ["<!-- DASHBOARDS:START (python export_pdf.py 가 다시 쓴다) -->",
             "## 대시보드 보기",
             "",
             f"목차 화면: {SITE}",
             "",
             "제목을 누르면 대시보드가 웹 화면 그대로 열린다.",
             "",
             "| 누구용 | 대시보드 제목 (누르면 화면이 열림) | 인쇄용 |",
             "|---|---|---|"]
    lines += [f"| {r['who']} | **[{r['title']}]({SITE}outputs/{r['file']})** | "
              f"[PDF]({prefix}pdf/{r['pdf']}) |" for r in rows]
    lines += ["", "깃허브 파일 목록에서 `.html` 파일을 누르면 코드로 보인다. 화면은 위 제목 링크로 연다.",
              "<!-- DASHBOARDS:END -->"]
    block = "\n".join(lines)
    text = readme.read_text(encoding="utf-8")
    pat = re.compile(r"<!-- DASHBOARDS:START.*?<!-- DASHBOARDS:END -->", re.S)
    if pat.search(text):
        text = pat.sub(lambda _: block, text)
    elif "## 폴더" in text:   # 처음 한 번: 맨 위 README는 ## 폴더 앞에 넣는다
        text = text.replace("## 폴더", block + "\n\n## 폴더", 1)
    else:                      # 그 밖의 README는 끝에 붙인다
        text = text.rstrip() + "\n\n" + block + "\n"
    readme.write_text(text, encoding="utf-8")


def main() -> None:
    edge = find_edge()
    PDF_DIR.mkdir(exist_ok=True)
    pages = [OUT / f for f in AUDIENCE if (OUT / f).exists()]
    pages += sorted(p for p in OUT.glob("*.html") if p.name not in AUDIENCE and not p.name.startswith("_print_"))
    if not pages:
        sys.exit("outputs/에 HTML이 없다. 먼저 python run_pipeline.py 를 돌린다.")
    rows = []
    for page in pages:
        pdf = PDF_DIR / (page.stem + ".pdf")
        export_pdf(edge, page, pdf)
        rows.append({"file": page.name, "pdf": pdf.name, "title": title_of(page),
                     "who": AUDIENCE.get(page.name, "기타 화면")})
        print(f"{page.name} -> pdf/{pdf.name} ({pdf.stat().st_size // 1024} KB) · {rows[-1]['who']} · {rows[-1]['title']}")
    write_index(rows)
    write_readme(rows, ROOT / "README.md", "outputs/")
    write_readme(rows, OUT / "README.md", "")   # outputs 폴더 화면에서도 파일 목록 아래에 보이게
    print("index.html, README.md·outputs/README.md의 '대시보드 보기' 표를 다시 만들었다.")


if __name__ == "__main__":
    main()

# 다시 결론: 화면을 바꿀 때마다 run_pipeline.py → export_pdf.py 순서로 돌리면 PDF·목차·README가 화면과 같아진다.
# 핵심 정리: PDF와 목차는 화면의 사본이다. 고칠 곳은 늘 파이프라인(analysis/)이고, 사본을 직접 고치지 않는다.
