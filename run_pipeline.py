"""파이프라인 전체를 한 번에 실행한다.

  python run_pipeline.py

순서: 계산(metrics) → 자동 점검(checks) → 화면(report)
새 데이터를 input/data/에 넣고 이 명령 하나만 실행하면 숫자·대시보드·숫자표가 모두 다시 만들어진다.
점검이 '실패'면 화면을 만들지 않고 멈춘다. '확인 필요'는 화면을 만들되 화면 위에 표시한다.
"""
import sys
from pathlib import Path

for s in (sys.stdout, sys.stderr):  # 윈도우 터미널에서 한글 출력으로 멈추지 않게
    try:
        s.reconfigure(encoding="utf-8")
    except Exception:
        pass

sys.path.insert(0, str(Path(__file__).resolve().parent / "analysis"))
import checks  # noqa: E402
import metrics  # noqa: E402
import report  # noqa: E402

print("1/3 계산")
metrics.main()
print("2/3 자동 점검")
result = checks.main()
if result["status"] == "fail":
    print("점검 실패 — 화면을 만들지 않고 멈춘다. outputs/checks.json을 확인할 것")
    sys.exit(1)
print("3/3 화면")
report.main()
print(f"끝. 점검 상태: {dict(pass_='통과', warn='확인 필요').get(result['status'] if result['status'] != 'pass' else 'pass_')}")
