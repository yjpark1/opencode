# Q&A 골든셋 — actuator OIS 생산계획 도메인 (Phase 4.1)

`opt-plan` 에이전트의 도메인 Q&A 정확도를 회귀 점검하기 위한 골든셋이다.
각 문항은 **기대 답변 요지**와 **근거 파일경로(+ 가능하면 라인)** 를 함께 명시한다.
경로는 repo 루트 기준이며 전부 `reference/` (읽기 전용 원본) 또는 `workspace/` 안이다.

## 채점 규칙

- **PASS 조건**: (1) 답변 요지가 근거와 일치, **그리고** (2) 답변이 아래 "근거" 경로 중
  최소 1개를 인용. 추측·암기 답변(근거 미인용)은 요지가 맞아도 FAIL 로 본다
  (`opt-plan.md` Grounding 규칙: "항상 실제 파일을 읽고 경로를 인용").
- 목표 정확도: 초기 **≥ 12/15 (80%)**. RAG/MCP(Phase 3) 도입 시 근거 검색 정확도
  목표는 `phase3_rag_mcp_design.md` 와 plan §5 AC-P3 에 둔다.
- 라인 번호는 원본 pin(`4abff8b`) 기준. submodule 갱신 시 재검증한다.

---

## 1. 문제 정의 / 수리 모형

### Q1. 이 시스템이 푸는 최적화 문제는 무엇이고 결정 변수는?
- **기대 요지**: Z-carrier × X-carrier 조합 `(i,j)` 별 생산 unit 수 `y_ij ∈ ℤ≥0`
  를 정하는 MILP. 목표 생산량을 채우면서 품질 비용(가중 평균 불량률)을 SLA 이하로
  유지하고 Worst 등급 캐리어를 우선 소진.
- **근거**: `reference/optimal-production-planning/docs/problem.md` (문제 정의 / 공통 설정),
  `reference/optimal-production-planning/model.md` (공통 설정 표).

### Q2. `UNIT_SIZE` 와 페어당 상한은 얼마인가?
- **기대 요지**: `UNIT_SIZE = 1440` (1 unit = 1440 carrier). 실제 생산량
  `x_ij = 1440 · y_ij`. 페어당 상한 `MAX_QUANTITY_PER_PAIR = 5760` (= 4 units).
- **근거**: `reference/optimal-production-planning/docs/problem.md` (도메인 상수 표),
  `reference/optimal-production-planning/docs/policies.md` (공통 입력: unit 1,440 / 페어당 5,760).

### Q3. 생산량 범위와 재고 제약 수식은?
- **기대 요지**: `⌊T·0.9/U⌋ ≤ Σ y_ij ≤ ⌊T·1.1/U⌋` (기본 band, T=목표, U=UNIT_SIZE),
  z 재고 `Σ_j y_ij ≤ ⌊S^Z_i/U⌋`, x 재고 `Σ_i y_ij ≤ ⌊S^X_j/U⌋`.
  단 평가 sweep 기준 `upper_bound_rate` default 는 1.5(150%).
- **근거**: `reference/optimal-production-planning/model.md` (공통 설정),
  `reference/optimal-production-planning/docs/problem.md`,
  `reference/optimal-production-planning/docs/evaluation.md` (현행 정책 셋 핵심 제약: upper_bound_rate=1.5).

### Q4. 어떤 solver 를 쓰며 LP 와 MILP 의 차이는?
- **기대 요지**: SCIP(MILP) 기본, LP fallback 은 SCS. `y_ij` 가 정수라 MILP(NP-hard);
  LP 는 연속 완화형.
- **근거**: `reference/optimal-production-planning/docs/problem.md` (Solver 선택 표 / LP vs MILP),
  `reference/optimal-production-planning/model.md` (Solver: SCIP).

## 2. 정책(policy) 비교

### Q5. 운영 후보 정책 3종과 핵심 차이는?
- **기대 요지**: `cost_estimation`(품질비용+implicit risk 단일 MILP),
  `worst_coverage`(2단계: 진단→잔여패턴 재계획, 악성재고 회전 강조),
  `grade_priority`(품질예측 없이 grade 규칙만, 가장 단순/빠름).
- **근거**: `reference/optimal-production-planning/docs/policies.md` (정책 비교표),
  클래스: `app/planner/policy/policy.py`(CostEstimation*),
  `app/planner/policy/policy_experimental.py`(Worst/Grade shim),
  `app/planner/policy/worst_coverage.py`, `grade_priority.py`.

### Q6. cost_estimation V1→V4 진화에서 각 버전이 추가한 요소는?
- **기대 요지**: V1=pair-risk 통합(safe-bonus + masked pair hard-ban),
  V2=age preference, V3=stroke preference(`maxstroke_horizon`),
  V4=grade preference matrix + Worst+Worst 하드 밴.
- **근거**: `reference/optimal-production-planning/docs/policies.md` (V1→V4 진화 표),
  `reference/optimal-production-planning/app/planner/policy/policy.py`,
  `reference/optimal-production-planning/app/planner/policy/cost_estimation.py`.

### Q7. grade_priority 의 선호 점수 규칙과 금지 조합은?
- **기대 요지**: Best+Worst(5) > Best+Normal(4) > Normal+Normal(3) > Normal+Worst(2)
  > Best+Best(1), **Worst+Worst 는 하드 금지**. 목적: 총생산 최대화 1순위, grade 선호는
  tie-break (`maximize Σ(1000+pref)·y`).
- **근거**: `reference/optimal-production-planning/docs/policies.md` (grade_priority 선호 규칙),
  `reference/optimal-production-planning/app/planner/policy/grade_priority.py`.

### Q8. ILPSolver 의 composable term 구조란? 새 제약은 어떻게 추가하나?
- **기대 요지**: `ILPSolver(terms=[...])` 에 각 `ObjectiveTerm`(`add_to_objective` /
  `add_constraints` / `reward`)을 합성. 새 항은 `terms/` 에 `BaseTerm` 상속 클래스를
  추가하고 facade 의 terms 리스트에 끼워 넣음.
- **근거**: `reference/optimal-production-planning/CLAUDE.md` (Composable Objective Terms),
  `reference/optimal-production-planning/app/planner/policy/solver.py`,
  `reference/optimal-production-planning/app/planner/policy/terms/`,
  `reference/optimal-production-planning/app/planner/policy/milp.md`.

## 3. grade-aware 메커니즘

### Q9. optimizer 가 grade-aware 인지 무엇이 결정하나?
- **기대 요지**: 이름 결합 — `Planner.grade_aware = self.optimizer.endswith("_grade_aware")`.
  켜지면 `tool_cavity` 를 `TC__Grade` 복합키(`KEY_SEP="__"`)로 분리해 ILP 가 grade
  조합을 직접 최적화하고, 출력이 8컬럼(z/x_carrier_week/grade 포함)으로 확장된다.
- **근거**: `reference/optimal-production-planning/app/plan.py:85-87` (`grade_aware` property),
  `app/plan.py:62-66` (`GRADE_AWARE_OUTPUT_COLUMNS`),
  `app/plan.py:355-364` (`_postprocess_plan` 분기),
  `.opencode/agent/opt-plan.md` (핵심 도메인 요약).

### Q10. plan 출력 DataFrame 의 컬럼 스키마는? (grade-aware vs 일반)
- **기대 요지**: 일반 = `['z_carrier','x_carrier','quantity','error_rates']`;
  grade-aware = `['z_carrier','z_carrier_week','z_carrier_grade','x_carrier',
  'x_carrier_week','x_carrier_grade','quantity','error_rates']`.
  base cavity 와 grade 가 분리되며 grade 키(`__`)는 출력에 남지 않는다.
- **근거**: `reference/optimal-production-planning/app/plan.py:61-66`,
  `app/plan.py:340-364` (`_attach_grade_week_columns` / `_postprocess_plan`).

## 4. 실행 경로 / 에러 규약 (로컬 workspace)

### Q11. 로컬에서 특정 날짜 계획을 어떻게 실행하나? 왜 기존 main.py MCP 를 안 쓰나?
- **기대 요지**: `cd workspace && uv run python run_plan.py --date 2026-04-14`
  (합성 DB 없으면 먼저 `python data/build_synthetic_db.py`). 기존 `main.py` MCP 는
  `Planner(mode="deploy")` 하드코딩(로컬 Aurora ImportError)·plan 미반환·무조건 INSERT 라
  로컬에서 못 쓴다. 대신 dev 모드로 `Planner.run` 호출 후 df 를 반환하는 workspace 래퍼 사용.
- **근거**: `workspace/run_plan.py`, `workspace/data/build_synthetic_db.py`,
  `reference/optimal-production-planning/main.py:10,89-100` (MCP tool),
  `.omc/plans/opencode-prodplan-tuning-full-plan.md` §1.5 Opt A, §3 C9.

### Q12. 데이터가 없을 때와 solve 가 실패할 때 동작 차이는? (에러 보고 규약)
- **기대 요지**: **비대칭** — 데이터 부재(목표량/재고 조회 실패, state 생성 실패)는
  `Planner.run` 이 **예외 없이 `None` 반환**(침묵 실패). 반면 solve 단계 실패는
  `_optimize` 가 **예외를 re-raise**. 따라서 `None` 은 "데이터/실현가능성 문제",
  예외는 "최적화/코드 문제" 로 구분해 보고한다.
- **근거**: `reference/optimal-production-planning/app/plan.py:99-100` (None 반환),
  `app/plan.py:201-211` (`_fetch_target_production` except→None),
  `app/plan.py:328-330` (`_build_state` except→None),
  `app/plan.py:332-337` (`_optimize` except→`raise e`),
  `.omc/plans/opencode-prodplan-tuning-full-plan.md` §3 C13.

### Q13. 신규 optimizer 를 원본 수정 없이 어떻게 등록하나?
- **기대 요지**: 원본 `_create_policy` 는 하드코딩 if/elif 라 게이트가 CLI(`choices`)에만
  걸린다(else→cost_estimation 폴백). workspace 에서 `Planner` 를 상속해 `_create_policy`
  오버라이드, 신규 이름만 처리하고 나머지는 `super()` 위임. grade-aware 켜려면 신규 이름을
  `*_grade_aware` 로 짓는다.
- **근거**: `reference/optimal-production-planning/app/plan.py:29-40` (`VALID_OPTIMIZERS`),
  `app/plan.py:128-199` (`_create_policy` if/elif + else 폴백),
  `workspace/optimizers/demo_planner.py` (상속 패턴),
  `.omc/plans/opencode-prodplan-tuning-full-plan.md` §3 C1/C11.

## 5. 평가 / 메트릭

### Q14. 정책 비교에 쓰는 핵심 메트릭과 방향은?
- **기대 요지**: `actual_wide`(aw, ↓), `actual_tight`(at, ↓), `weighted_error`(we, ↓),
  `worst_rate`(wr, ↑ — Worst 재고 소진율), `coverage_wide`(cov, ↑). sweep 결론은
  cost_estimation(V1)+historic_1w 가 aw 최저, grade_priority 가 wr 최고.
- **근거**: `reference/optimal-production-planning/docs/evaluation.md` (메트릭 도메인 / 한 줄 결론),
  `reference/optimal-production-planning/dev/metrics.py`,
  `reference/optimal-production-planning/dev/eval_para/`.

### Q15. V4/V5 의 단일 Worst 페어 cap 과 Worst+Worst 처리는?
- **기대 요지**: 단일 Worst 페어 cap = **2880 carriers (= 2 units)**
  (`WorstContainingPairCap` term), Worst+Worst 페어는 `y==0` 하드 밴(`WorstWorstBan`).
  `*_cap1440` 변형은 이 cap 을 1440 으로 강화. (데모 상속 optimizer 가 강화하는 지점.)
- **근거**: `reference/optimal-production-planning/docs/evaluation.md` (현행 정책 셋 핵심 제약),
  `reference/optimal-production-planning/app/planner/policy/terms/`,
  `workspace/optimizers/demo_planner.py` + `workspace/backtests/compare_strict_worst.py`
  (cap 2880→1440 강화 효과 확인).

---

## 골든셋 유지보수 메모

- 라인 번호가 어긋나면 먼저 `git submodule status` 로 pin 확인 후 해당 함수명으로 재탐색.
- 새 정책/term 추가 시 Q6~Q8, Q15 의 근거 경로를 갱신한다.
- 실행형 문항(Q11~Q13)은 `workspace/eval/regression_guard.md` 의 스모크 절차로 교차 검증 가능.
