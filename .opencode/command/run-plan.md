---
description: 특정 날짜 생산계획을 합성 DB로 실행하고 도메인 관점으로 해석
agent: opt-plan
---

`$ARGUMENTS` 날짜(`YYYY-MM-DD`, 미지정 시 합성 DB 검증일 `2026-04-14`)에 대해
workspace 실행 경로(`workspace/run_plan.py`)로 Planner를 **dev 모드**로 돌린 결과다.
원본 `reference/.../app/main.py` MCP는 호출하지 않는다(C9: deploy 하드코딩·INSERT·무반환).
합성 DB가 없으면 먼저 `data/build_synthetic_db.py`로 빌드한다.

## PLAN 실행 결과

!`cd workspace && { D="$ARGUMENTS"; D="${D:-2026-04-14}"; [ -f data/synthetic_planning.db ] || python data/build_synthetic_db.py; uv run python run_plan.py --date "$D"; } 2>&1`

## 해석 지침

위 출력(plan DataFrame)을 **도메인 관점**에서 해석해 보고하라. 추측하지 말고 출력값을 근거로:

1. **optimizer**: 어떤 정책으로 풀었나. 이름이 `_grade_aware`로 끝나면 grade-aware 흐름이 켜진 것
   (`Planner.grade_aware = optimizer.endswith("_grade_aware")`, `app/plan.py:86` — C11):
   `tool_cavity`가 `TC__Grade` 복합키(`KEY_SEP="__"`)로 분리돼 ILP가 grade 조합을 직접 최적화한다.
2. **grade 조합**: 각 행의 `z_carrier_grade` × `x_carrier_grade`(Best/Normal/Worst) 페어링과 그 의미.
   Worst 포함 페어의 비중·상한, Best↔Best 선호 여부.
3. **quantity**: `UNIT_SIZE=1440`의 배수인지(`y[i,j]` = z_items[i]×x_items[j] 페어링 unit 수).
   목표 `total`(planned_quantity) 대비 충족률.
4. **error_rate / cost_quality**: 선택된 조합의 예상 불량/품질비용 관점(estimator=`default_table`,
   baseline `app/default_table/carrier_combination_qty.csv` 읽기전용 참조).
5. **재고 제약**: z/x raw material 재고가 페어링을 어떻게 제약했는지(재고 ≥ 목표여야 실현가능).

### 에러 보고 규약 (C13)
- `plan=None`(plan rows 미출력, exit 1): 데이터 부재/실현불가의 **침묵 실패**다 — 예외 아님
  (`app/plan.py:99-100`, `:209-211`). 해당 날짜 행 존재·재고/목표 균형을 점검하라.
- exit 2(`합성 DB 없음`): `cd workspace && python data/build_synthetic_db.py` 선행 필요.
- 반대로 traceback(예외)이 보이면 그건 solver 단계의 `raise`(`app/plan.py:337`)다 — None(침묵)과 구분해 보고.
