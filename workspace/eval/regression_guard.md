# 회귀 가드 — 신규 optimizer 작업 시 기존 동작 보존 절차 (Phase 4.2)

신규 optimizer/term 을 `workspace/` 에 추가할 때 **원본(`reference/`)을 한 줄도 바꾸지
않았음**과 **기존 baseline 동작이 보존됨**을 확인하는 체크리스트다. 로컬은 합성 시드
DB(`workspace/data/synthetic_planning.db`) 기준이며, 실데이터 회귀는 배포환경 책임이다
(plan §10 Q1).

## 전제 (위반 시 가드 무효)

1. 원본 `reference/optimal-production-planning/app/**` 는 **읽기 전용**. 신규 정책은
   복사 금지, `app.planner.policy` 클래스를 **상속**해 확장한다
   (`.opencode/agent/opt-plan.md` 절대규칙 3, `workspace/optimizers/demo_planner.py` 패턴).
2. reference 를 import 하는 모든 스크립트는 파일 맨 위에서 `sys.dont_write_bytecode = True`
   를 설정한다. 안 하면 `__pycache__/*.pyc` 가 원본 트리에 떨어지고, 그 경로는
   원본 `.gitignore` 라 `git status` 가 못 잡는다(= plan §3 C12 사각, 실증됨).
3. 신규/수정 파일은 `.opencode/` 와 `workspace/` 안에서만. `default.toml` 미수정 —
   경로 주입은 `_config_cache` 시드로 한다(`workspace/run_plan.py:_seed_config`).

## A. 원본 무결성 검증 (plan §5 AC-P2b — 파일 스냅샷, git status 단독 금지)

`git status` 는 gitignore 경로(`__pycache__/`, `.venv`, `app/default_table_live/`)를
못 보므로 **파일 수 + mtime 스냅샷**으로 확인한다.

작업 전 스냅샷:
```bash
cd /Users/yj.park/Documents/PythonProjects/innotek_opt/opencode
find reference/optimal-production-planning -type f -printf '%P\t%T@\n' | sort > /tmp/ref_before.txt
```

신규 optimizer 실행/백테스트 후 스냅샷·비교:
```bash
find reference/optimal-production-planning -type f -printf '%P\t%T@\n' | sort > /tmp/ref_after.txt
diff /tmp/ref_before.txt /tmp/ref_after.txt && echo "OK: reference 불변" || echo "FAIL: 원본 변경 감지"
```
- macOS `find` 에 `-printf` 가 없으면: `find ... -type f -exec stat -f '%N %m' {} \; | sort`.
- 보조 확인: `git submodule status` 가 pin `4abff8b` 표시(AC-P1), 그리고
  `cd reference/optimal-production-planning && git status --porcelain` 이 공백.
- **반드시 통과 기준**: `app/default_table_live/` 와 `.venv/` 가 reference 안에 새로
  생기지 않았음(생기면 CWD/출력경로가 잘못 잡힌 것 — plan §3 C12).

## B. baseline 동작 보존 (회귀 본체)

신규 optimizer 는 **baseline 출력을 바꾸면 안 된다** — 자기 이름 분기만 처리하고
나머지는 `super()._create_policy()` 에 위임해야 한다(`demo_planner.py:19-21`).

1. baseline 스모크(신규 코드 도입 전후 동일해야 함):
   ```bash
   cd workspace
   [ -f data/synthetic_planning.db ] || uv run python data/build_synthetic_db.py
   uv run python run_plan.py --date 2026-04-14 --optimizer cost_estimation_v4_tuned_grade_aware
   ```
   기대(AC-P2a): `plan=None` 아님, **비어있지 않은** df, grade-aware 8컬럼 스키마
   (`z/x_carrier`, `*_week`, `*_grade`, `quantity`, `error_rates`), 컬럼명에 `__` 없음,
   `quantity` 는 1440(UNIT_SIZE) 배수.
2. 결정성: 같은 날짜·optimizer 2회 실행 시 행 수·`quantity` 합 동일.
   (solver 비결정성 의심 시 행 단위가 아니라 `quantity.sum()` 과 worst_pair_max 로 비교.)
3. baseline csv 를 보존본으로 저장해 두고 신규 작업 후 비교:
   ```bash
   uv run python run_plan.py --date 2026-04-14 --optimizer cost_estimation_v4_tuned_grade_aware
   cp outputs/plan_cost_estimation_v4_tuned_grade_aware@2026-04-14.csv outputs/_baseline_ref.csv
   # ...신규 optimizer 작업...
   uv run python run_plan.py --date 2026-04-14 --optimizer cost_estimation_v4_tuned_grade_aware
   diff outputs/_baseline_ref.csv outputs/plan_cost_estimation_v4_tuned_grade_aware@2026-04-14.csv \
     && echo "OK: baseline 불변" || echo "REVIEW: baseline 출력 변동"
   ```

## C. 신규 optimizer 효과 검증 (의도한 변화만)

baseline 은 그대로 두고 신규 optimizer 에서만 의도한 차이가 나야 한다.
```bash
cd workspace && uv run python backtests/compare_strict_worst.py
```
기대: 두 plan 모두 `None` 아님. demo(상속) 가 강화한 제약이 반영 —
단일 Worst 페어 최대 quantity 가 baseline 대비 줄고 `≤ 1440`
(`compare_strict_worst.py:_worst_pair_max`, cap 2880→1440).

**오판 방지(plan §9 Pre-mortem 3 = C11)**: 신규 optimizer 가 baseline 과 **동일 결과**면
효과 없음으로 단정하기 전에 grade-aware 점화 여부부터 확인 — 이름이 `*_grade_aware` 로
끝나지 않으면 grade 데이터 흐름이 꺼져 grade term 이 무력화된다
(`reference/optimal-production-planning/app/plan.py:85-87`).

## D. (선택) 원본 회귀 테스트 — env 구성 후 (plan §5 AC-P4)

원본 `tests/` 통과 수가 신규 작업 전후 불변인지 확인. 단 env(plan §3 C4: 무겁고
`requires-python==3.14.3`)·`.venv` workspace 격리 구성이 끝난 뒤에만 실행한다.
```bash
cd reference/optimal-production-planning && uv run pytest -q   # .venv 가 workspace 격리됐을 때만
```
- 미구성 상태면 이 스텝은 **SKIP** 으로 보고하고 A~C 로 가드한다(원본 무결성 우선).
- `tests/test_plan_output_schema.py` 는 `Planner.__new__` 로 DB 우회 → 데이터 무관 스키마
  검증이라 합성 DB 없이도 의미 있는 회귀 신호(plan §3 C6).

## 보고 양식 (작업 완료 시)

- 원본 무결성(A): PASS/FAIL + diff 결과 + submodule pin.
- baseline 보존(B): PASS/FAIL + 행수/quantity 합 비교.
- 신규 효과(C): 변화 지표(worst_pair_max 등) before/after.
- 원본 테스트(D): 통과 수 또는 SKIP 사유.
- 어떤 항목이든 건너뛰었으면 사유를 명시(누락을 "통과"로 보고 금지).
