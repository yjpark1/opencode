---
description: baseline vs 상속 신규 optimizer 백테스트 비교 실행·해석
agent: opt-plan
---

workspace 백테스트(`workspace/backtests/compare_strict_worst.py`)를 실행한 결과다.
같은 날짜·합성 데이터로 두 정책을 비교한다:
- **baseline**: `cost_estimation_v4_tuned_grade_aware`
- **상속 신규**: `cost_estimation_v4_strict_worst_grade_aware`
  — 원본 `CostEstimationPolicyV4`를 상속해 단일 Worst 페어 cap을 2 unit(2880) → 1 unit(1440)으로 강화.

## 백테스트 결과

!`cd workspace && { [ -f data/synthetic_planning.db ] || python data/build_synthetic_db.py; uv run python backtests/compare_strict_worst.py; } 2>&1`

## 해석 지침

위 출력을 근거로 baseline vs demo를 비교해 보고하라:

1. **핵심 지표**: 두 정책의 `rows`, `total_qty`, `worst_pair_max`를 나란히 비교.
   demo의 `worst_pair_max ≤ 1440`이면 강화된 cap 제약이 plan에 반영된 것(아니면 미반영·미점화 의심).
2. **grade 재배분**: cap 강화로 Worst 포함 페어가 어떻게 줄고 다른 grade 조합(Best/Normal)으로
   대체됐는지 설명. `z_carrier_grade`×`x_carrier_grade` 분포 변화를 짚어라.
3. **상속 정당성 (C1/C11)**: 신규 정책은 원본을 복사하지 않고 **상속**(속성 `WORST_PAIR_UNITS` 1개만 변경,
   `workspace/optimizers/strict_worst.py`)했고, `Planner._create_policy` 오버라이드로 디스패치했다
   (`workspace/optimizers/demo_planner.py`). 두 이름 모두 `_grade_aware`로 끝나 grade-aware가 켜진다.
   원본 `reference/.../app/`은 무수정.
4. **효과 판정 (trade-off)**: cap 강화가 `total_qty`(목표 충족)에 준 영향을 보고.
   차이가 없으면 grade_aware 미점화이거나, 합성 재고가 목표보다 충분(재고>>목표)해 cap이
   비구속(non-binding)이었을 가능성을 점검하라(Pre-mortem #3).

### 에러 (C13)
- 어느 한쪽 `plan=None`이면 데이터/실현가능성 문제(침묵 실패, `app/plan.py:99-100`).
  합성 DB의 날짜 행·재고/목표 균형을 점검하라. traceback이면 solver `raise`(`app/plan.py:337`)와 구분.
