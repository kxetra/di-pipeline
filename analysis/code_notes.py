"""책임자용 대시보드의 '코드 읽기'에 쓰는 해설.

anchor = 코드 안의 실제 글자. report.py가 그 글자가 있는 줄을 찾아 줄 번호를 매긴다(손으로 적지 않는다).
코드가 바뀌어 anchor를 못 찾으면 report.py가 멈추고 알려 준다 — 해설이 코드와 어긋나지 않게.
kind: setup(설정) · rule(공식 정의) · calc(계산) · check(점검) · io(읽기·쓰기) · flow(실행 순서)
"""

FILES = [
    {"file": "run_pipeline.py", "title": "실행 명령 하나", "summary": "파이프라인의 입구다. 계산 → 점검 → 화면을 정해진 순서로 부르고, 점검이 실패하면 화면을 만들지 않고 멈춘다.",
     "notes": [
         {"anchor": 's.reconfigure(encoding="utf-8")', "kind": "setup", "title": "한글 출력 고정", "role": "윈도우 터미널의 글자 방식(cp949)을 UTF-8로 바꾼다", "why": "12/3 재실행 때 과제 도구가 한글 출력에서 멈췄다. 같은 일로 파이프라인이 멈추지 않게 맨 앞에서 막는다"},
         {"anchor": "metrics.main()", "kind": "flow", "title": "1단계 계산", "role": "모든 숫자를 계산해 metrics.json을 만든다", "why": "화면보다 숫자를 먼저 만든다. 숫자가 한 파일에 모여 있어야 점검과 화면이 같은 숫자를 쓴다"},
         {"anchor": "result = checks.main()", "kind": "flow", "title": "2단계 점검", "role": "계산 결과를 다른 방법으로 다시 세어 맞춘다", "why": "화면을 만들기 전에 숫자를 믿을 수 있는지 먼저 확인한다"},
         {"anchor": 'if result["status"] == "fail":', "kind": "check", "title": "실패하면 멈춤", "role": "점검이 실패면 sys.exit(1)로 끝낸다", "why": "틀린 숫자가 화면에 나가는 것보다 멈추는 편이 안전하다"},
         {"anchor": "report.main()", "kind": "flow", "title": "3단계 화면", "role": "대시보드 세 개와 숫자표를 만든다", "why": "화면은 마지막에, 계산·점검 결과만 읽어서 만든다"},
     ]},
    {"file": "config.py", "title": "가정값 한 곳", "summary": "사람이 정하는 가정값만 모았다. 데이터에서 정할 수 있는 것(비교 달·캠페인·할인율)은 여기 두지 않는다.",
     "notes": [
         {"anchor": "WINDOW_DAYS = 30", "kind": "setup", "title": "재구매 관찰 기간", "role": "30일 재구매의 '30'", "why": "공식 정의의 숫자를 코드 곳곳에 박지 않고 한 곳에 둔다. 바꾸면 모든 계산이 따라 바뀐다"},
         {"anchor": "MARGIN = 0.30", "kind": "setup", "title": "이익률 가정", "role": "손익분기 계산의 이익률", "why": "데이터에 없는 가정이다. 재무팀 자료를 받으면 이 한 줄만 고치면 손익이 모두 다시 계산된다"},
         {"anchor": "REWARD_AMOUNT = 3000", "kind": "setup", "title": "적립금 금액", "role": "두 번째 구매 적립금 실험 금액", "why": "실험 설계가 바뀌면 여기만 고친다"},
         {"anchor": "ALPHA_Z = 1.96", "kind": "setup", "title": "유의수준 5%", "role": "표본 크기 계산에 쓰는 기준값", "why": "실험 표본 계산의 업계 표준값(유의수준 5%, 검정력 80%)을 이름 붙여 둔다"},
     ]},
    {"file": "analysis/definitions.py", "title": "공식 정의 한 곳", "summary": "재무팀·CRM팀이 합의한 정의를 코드로 옮긴 곳이다. 계산·점검·스킬이 모두 이 파일만 쓴다. 정의가 바뀌면 여기만 고친다.",
     "notes": [
         {"anchor": "def tables():", "kind": "io", "title": "원본 읽기 (한 번만)", "role": "CSV 다섯 개를 읽는다. 위의 @lru_cache가 결과를 기억해 두 번 읽지 않는다", "why": "원본은 읽기만 한다(고치지 않음). 캐시로 같은 파일을 여러 번 읽는 낭비를 막는다"},
         {"anchor": "def data_end():", "kind": "rule", "title": "데이터 끝 날짜 (자동)", "role": "주문 시각의 최댓값으로 관찰 기준일을 정한다", "why": "날짜를 코드에 박지 않는다. 11월 데이터가 오면 저절로 12월 1일이 된다"},
         {"anchor": 'is_slip = orders["order_id"].str.startswith("C")', "kind": "rule", "title": "취소 전표 찾기", "role": "주문 번호가 C로 시작하는 줄을 찾는다", "why": "공식 정의 ②. 취소 전표는 주문이 아니다"},
         {"anchor": 'offset = set(orders.loc[is_slip, "ref_order_id"].dropna())', "kind": "rule", "title": "상쇄된 원 주문", "role": "전표가 가리키는 원 주문 번호를 모은다", "why": "공식 정의 ③. 3,600만 원짜리 O110065처럼 상태가 '배송 완료'여도 빼야 한다"},
         {"anchor": 'v = orders[(orders["status"] != "canceled") & ~is_slip & ~orders["order_id"].isin(offset)].copy()', "kind": "rule", "title": "유효 주문 = 세 조건", "role": "취소·전표·상쇄된 원 주문을 한 번에 뺀다", "why": "&(그리고)와 ~(아님)으로 세 조건을 한 줄에 겹친다. 불리언 마스크라고 부른다"},
         {"anchor": 'raise ValueError("member_id로 이어지지 않는 유효 주문이 있다', "kind": "check", "title": "연결이 끊기면 멈춤", "role": "고객 번호가 회원으로 이어지지 않으면 오류를 낸다", "why": "조용히 넘어가면 고객 수가 틀린다. 문제는 크게 드러나야 한다"},
         {"anchor": 'f["coupon"] = f["first_campaign"].notna()', "kind": "rule", "title": "쿠폰 고객 (자동)", "role": "첫 유효 주문에 캠페인 코드가 있으면 쿠폰 고객", "why": "'FALL_FIRST'라는 이름을 박지 않는다. 다음 달 새 캠페인 코드도 저절로 잡힌다"},
         {"anchor": 'f[col] = f["days_to_2nd"].le(days).fillna(False)', "kind": "rule", "title": "N일 재구매", "role": "두 번째 주문이 첫 주문 후 N일 안이면 참", "why": "공식 정의 '첫 주문 시각 < t ≤ +30일'. 두 번째 주문이 없으면 거짓(fillna)"},
         {"anchor": "def comparison_months():", "kind": "rule", "title": "비교할 두 달 (자동)", "role": "30일 관찰이 끝난 마지막 두 코호트를 고른다", "why": "12/2 판에서 '9월'을 박아 다음 달에 따라오지 않았던 바로 그 자리. 이제 데이터를 보고 정한다"},
         {"anchor": "def baseline_months(upto):", "kind": "rule", "title": "'평소' 기간 (자동)", "role": "캠페인이 처음 나온 달 이전의 코호트", "why": "'6~8월'을 박지 않는다. 캠페인 시작 달이 바뀌어도 따라간다"},
         {"anchor": "def discount_rate():", "kind": "rule", "title": "할인율 (자동)", "role": "같은 상품의 쿠폰 주문 단가 ÷ 쿠폰 없는 주문 단가", "why": "할인이 가격에 이미 반영된 것을 데이터로 발견했다(20%). 손익 계산의 바탕이다"},
     ]},
    {"file": "analysis/metrics.py", "title": "모든 숫자 계산", "summary": "관찰이 끝난 달마다 '지난달 vs 이번 달' 비교 묶음을 만들어 metrics.json 하나로 낸다. 대시보드는 이 파일만 읽는다.",
     "notes": [
         {"anchor": 'def rate(df, col="rep"):', "kind": "calc", "title": "비율 계산 하나로", "role": "고객 수·재구매 수·재구매율을 한 번에 돌려준다", "why": "같은 계산을 여러 곳에서 따로 쓰면 어긋난다. 함수 하나로 모은다"},
         {"anchor": "def mix_adjusted(f_base, f_target, col):", "kind": "calc", "title": "구성 보정", "role": "이번 달 그룹별 재구매율 × 지난달 그룹 비중", "why": "'고객의 질'과 '구성 변화'를 나누는 핵심 근거(27.7%). 업계에서는 표준화(가중 평균)라고 부른다"},
         {"anchor": "def revisit_flags(members_df, days):", "kind": "calc", "title": "행동 데이터: 재방문", "role": "첫 구매 뒤 N일 안에 웹 방문이 있었나", "why": "주문만 보지 않고 행동 로그로 선행 지표(7일 재방문)를 만든다"},
         {"anchor": "def block(base, target):", "kind": "calc", "title": "비교 묶음 하나", "role": "두 달을 받아 사실 확인·원인·고객층·행동·손익을 모두 계산한다", "why": "달을 '입력'으로 받으므로 어느 달이든 같은 계산이 돈다. 파이프라인의 심장이다"},
         {"anchor": "lift_be = r0 * vm / (vm - c) - r0 if vm > c else None", "kind": "calc", "title": "적립금 본전선", "role": "재구매가 몇 %p 올라야 적립금 비용을 메우나", "why": "쿠폰 없이도 다시 살 사람에게 주는 비용(새는 비용)까지 넣은 식이다"},
         {"anchor": "for b, t in zip(done, done[1:]):", "kind": "flow", "title": "모든 달을 돌며", "role": "(6→7월), (7→8월), (8→9월)…마다 묶음을 만든다", "why": "대시보드에서 비교할 달을 고를 수 있게 하는 부분이다"},
         {"anchor": 'blk["commentary"] = c(blk) if c else None', "kind": "rule", "title": "해석 붙이기", "role": "그 달 해석이 있으면 붙이고, 없으면 비워 둔다", "why": "숫자는 자동, 해석은 사람. 비어 있으면 화면이 '해석 갱신 필요'를 띄운다"},
         {"anchor": 'json.dumps(data, ensure_ascii=False, indent=1)', "kind": "io", "title": "결과를 한 파일로", "role": "모든 숫자를 metrics.json에 쓴다", "why": "점검과 화면이 같은 숫자를 읽게 한다. 사람이 숫자를 옮겨 적을 일이 없어진다"},
     ]},
    {"file": "analysis/commentary.py", "title": "분석가 해석", "summary": "결론·시사점·제안 문장은 사람이 달마다 쓴다. 문장 안의 숫자는 적지 않고 계산 결과(b)에서 채운다.",
     "notes": [
         {"anchor": "def sep_2026(b):", "kind": "rule", "title": "9월 해석 (박근아, 12/2)", "role": "8월 → 9월 비교의 해석과 제안", "why": "해석은 판단이라 자동으로 만들지 않는다. 10월은 이야기가 달랐다(쿠폰 없는 고객도 하락)"},
         {"anchor": "COMMENTARY = {", "kind": "rule", "title": "달별 해석 목록", "role": "어느 달에 해석이 있는지 정한다", "why": "새 달 해석을 쓰면 여기에 한 줄 더한다"},
     ]},
    {"file": "analysis/checks.py", "title": "자동 점검", "summary": "계산을 믿어도 되는지 매번 확인하고 checks.json에 남긴다. 통과·확인 필요·실패 세 단계.",
     "notes": [
         {"anchor": "def recount():", "kind": "check", "title": "다른 방법으로 다시 세기", "role": "pandas가 아닌 csv 모듈로 처음부터 센다", "why": "같은 방법으로 두 번 세면 같은 실수를 반복한다. 방법이 달라야 검증이 된다"},
         {"anchor": 'res.append({"name": f"부분의 합', "kind": "check", "title": "부분의 합 = 전체", "role": "쿠폰+쿠폰 없음, 가입 경로 합이 전체와 같은가", "why": "빠지거나 두 번 센 고객이 없는지 가장 싸게 확인하는 방법이다"},
         {"anchor": 'has_c = blk.get("commentary") is not None', "kind": "check", "title": "해석이 이번 달 것인가", "role": "최신 비교에 해석이 없으면 '확인 필요'", "why": "지난달 해석이 새 숫자 옆에 붙는 사고를 막는다"},
         {"anchor": "def numbers_in(text):", "kind": "check", "title": "메모 숫자 찾기", "role": "메모에서 소수점·%·100 이상 숫자를 뽑는다", "why": "메모의 숫자가 계산 결과와 같은지 기계가 대조한다"},
         {"anchor": 'status = "fail" if any(', "kind": "check", "title": "전체 판정", "role": "하나라도 실패면 실패, 확인 필요가 있으면 확인 필요", "why": "run_pipeline이 이 판정으로 멈출지 정한다"},
     ]},
    {"file": "analysis/report.py", "title": "화면 만들기", "summary": "metrics.json과 checks.json을 템플릿에 넣어 대시보드를 만든다. 숫자를 손으로 적지 않는다.",
     "notes": [
         {"anchor": 'NOTICE = "<!-- 자동 생성 파일', "kind": "io", "title": "직접 고치지 말 것", "role": "만든 HTML 맨 위에 경고를 단다", "why": "누가 화면을 손으로 고치면 다음 실행에 사라지고 숫자도 어긋난다. 고칠 곳은 템플릿이다"},
         {"anchor": 'html = html.replace("__DATA__"', "kind": "io", "title": "데이터 끼워 넣기", "role": "템플릿의 __DATA__ 자리에 계산 결과(JSON)를 넣는다", "why": "화면(템플릿)과 숫자(데이터)를 나눈다. 화면은 그대로, 숫자만 매달 바뀐다"},
     ]},
]

LITERACY = [
    {"term": "함수 (def)", "meaning": "이름 붙인 작업 묶음. 입력을 받아 결과를 돌려준다", "here": "block(base, target), rate(df)", "why": "같은 계산을 한 곳에 두면 고칠 곳도 한 곳이다. '달'을 입력으로 받으면 어느 달이든 같은 계산이 돈다"},
    {"term": "모듈과 import", "meaning": "다른 파일의 함수를 가져다 쓴다", "here": "import definitions as D", "why": "정의를 한 파일에 두고 여러 파일이 가져다 쓰는 것이 '정의는 한 곳'의 실제 모습이다"},
    {"term": "설정값 분리", "meaning": "가정·기준을 코드 밖 한 파일에 둔다", "here": "config.py", "why": "하드코딩(코드 속 '2026-09')이 다음 달 실패의 원인이었다"},
    {"term": "데이터프레임 (pandas)", "meaning": "표 형태의 데이터. 행과 열", "here": "tables(), first_orders()", "why": "CSV를 표로 읽어 걸러 내고(필터), 묶고(groupby), 잇는다(merge)"},
    {"term": "불리언 마스크", "meaning": "참·거짓 목록으로 행을 고른다. & 그리고, ~ 아님", "here": "유효 주문 세 조건", "why": "정의의 조건을 그대로 코드로 옮길 수 있다"},
    {"term": "merge (조인)", "meaning": "두 표를 같은 열로 잇는다", "here": "주문 → customers → members", "why": "customer_id는 주문마다 새로 생겨서 회원(member_id)으로 이어야 고객을 셀 수 있다. 조인으로 행이 불어나지 않는지도 점검 대상이다"},
    {"term": "groupby", "meaning": "같은 값끼리 묶어 집계한다", "here": "코호트별·가입 경로별 재구매율", "why": "'나눠서 보기'(쿠폰 여부, 가입 경로)가 원인 분석의 기본 도구다"},
    {"term": "캐시 (@lru_cache)", "meaning": "한 번 계산한 결과를 기억한다", "here": "tables(), valid_orders()", "why": "같은 CSV를 여러 번 읽지 않아 빠르다"},
    {"term": "예외 (raise)", "meaning": "문제가 생기면 일부러 멈춘다", "here": "member_id 연결 끊김, 점검 실패", "why": "틀린 숫자를 조용히 내는 것보다 크게 멈추는 편이 안전하다"},
    {"term": "JSON", "meaning": "숫자와 글을 담는 표준 파일 형식", "here": "metrics.json, checks.json", "why": "파이썬 계산과 웹 화면이 같은 숫자를 주고받는 다리다"},
    {"term": "템플릿", "meaning": "모양은 고정하고 내용 자리만 비워 둔 파일", "here": "templates/*.html의 __DATA__", "why": "화면 디자인과 숫자를 나눠, 매달 숫자만 바꿔 끼운다"},
    {"term": "멱등성", "meaning": "같은 입력으로 몇 번을 돌려도 같은 결과", "here": "run_pipeline.py 전체", "why": "다시 돌려도 안심할 수 있어야 파이프라인이다"},
    {"term": "재실행 시험", "meaning": "데이터를 바꿔 다시 돌려 보는 시험", "here": "11월 데이터로 9월 → 10월 전환 확인", "why": "'다음 달에도 맞는가'를 실제로 확인하는 방법이다"},
]
