# di-pipeline — 모두마켓 분석 파이프라인

<!-- Day 5에 '처음 보는 사람이 10분 안에 돌릴 수 있게' 다시 쓴다. -->

모두마켓의 주문과 웹 이벤트 데이터로 마케팅팀장의 질문에 답하고 대시보드를 만든다.
새 데이터가 들어오면 다시 돌아 대시보드를 갱신하는 것이 목표다.

## 폴더

| 폴더·파일 | 내용 |
|---|---|
| `input/context.md` | 누가, 어떤 결정을 앞두고, 무엇을 묻나. 용어의 정의 |
| `input/data/` | 원본 데이터 (합성 데이터 '모두마켓'). 고치지 않는다 |
| `config.py` | 가정값 한 곳 (이익률, 적립금 금액, 관찰 기간). 재무 자료를 받으면 여기만 고친다 |
| `analysis/definitions.py` | 공식 정의 한 곳 (유효 주문, 회원 기준 고객, 코호트, 재구매, 할인율 감지) |
| `analysis/metrics.py` | 모든 숫자 계산 → `outputs/metrics.json` (관찰이 끝난 달마다 비교 묶음) |
| `analysis/commentary.py` | 분석가 해석 — 비교한 달마다 사람이 쓴다. 숫자는 적지 않고 계산에서 채운다 |
| `analysis/checks.py` | 자동 점검 (다른 방법으로 다시 세기, 부분의 합, 해석·메모가 이번 달 것인지) → `outputs/checks.json` |
| `analysis/report.py`, `analysis/templates/` | 대시보드 두 개와 숫자표를 계산 결과로 만든다 |
| `outputs/` | 답(`answer.md`), 메모(`memo.md`), 대시보드(`dashboard.html` 마케팅팀장용, `dashboard_2.html` 고객관리 담당자용), 숫자표(`numbers.md`) |
| `notes/` | 날마다의 기록지 |

날마다 이 저장소에 파일이 더해진다(`CLAUDE.md`, `.claude/skills/`, `definitions.py`, `dashboard/` 등).

## 실행

```bash
python run_pipeline.py
```

계산 → 자동 점검 → 화면 순서로 한 번에 돈다. 점검이 "실패"면 화면을 만들지 않고 멈춘다.

**새 달 데이터가 들어오면**
1. `input/data/`에 새 CSV를 넣고 `python run_pipeline.py`를 실행한다. 비교할 달(30일 관찰이 끝난 마지막 두 코호트), 캠페인 코드, 할인율은 데이터에서 자동으로 정해진다.
2. 대시보드 맨 위에 "해석 갱신 필요"가 뜨면, 분석가가 새 달 데이터를 보고 `analysis/commentary.py`에 해석을 쓴 뒤 다시 실행한다.
3. 메모(`outputs/memo.md`)를 새 달 기준으로 고치면, 자동 점검이 메모의 숫자가 계산 결과와 같은지 확인한다.

대시보드는 사람이 숫자를 적지 않는다. `outputs/dashboard*.html`은 실행할 때마다 새로 만들어지므로 직접 고치지 않는다 (화면을 바꾸려면 `analysis/templates/`를 고친다).

<!-- 수업 과제, 참고 문서, 도구는 이 저장소 밖의 수업 키트(di-kit)에 있다. -->
