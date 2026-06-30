---
description: workspace에 기존 policy를 상속한 신규 optimizer를 스캐폴딩 (원본 미수정)
agent: opt-plan
---

요청한 제약/기능: **$ARGUMENTS**

위 요청을 만족하는 신규 optimizer를 `workspace/optimizers/`에 추가하라.
원본 `reference/.../app/`은 **절대 수정·복사하지 말고**, 기존 policy 클래스를 **상속(import)** 해 확장한다.

## 현재 optimizers / 등록 게이트

!`cd workspace && ls -1 optimizers/*.py 2>/dev/null; echo '--- 원본 VALID_OPTIMIZERS (참고, CLI 전용 게이트) ---'; grep -n 'VALID_OPTIMIZERS\|def _create_policy' ../reference/optimal-production-planning/app/plan.py 2>/dev/null | head`

## 스캐폴딩 절차 (strict_worst + demo_planner 패턴)

참조 파일: `workspace/optimizers/strict_worst.py`(정책 상속), `workspace/optimizers/demo_planner.py`(Planner 상속+디스패치).

1. **정책 클래스** — `workspace/optimizers/<name>.py`:
   - `from app.planner.policy import CostEstimationPolicyV4`(또는 요청에 맞는 기존 클래스)를 **상속**.
   - 최소 변경만 오버라이드한다(예: `WORST_PAIR_UNITS` 같은 클래스 속성, 또는 `terms` 구성/신규 term 추가).
     원본 로직을 복사하지 말 것 — 한 곳만 바꿔도 되면 속성 1개 오버라이드로 끝낸다.

2. **Planner 디스패치** — `workspace/optimizers/<name>_planner.py` (demo_planner.py 패턴):
   - `Planner`를 상속하고 `_create_policy`를 오버라이드.
   - `if self.optimizer != <NEW_OPTIMIZER>: return super()._create_policy()` 로 **신규 이름만** 처리하고
     나머지는 위임한다(C1: 원본 `_create_policy`는 하드코딩 if/elif라 신규 이름을 원본 수정 없이 등록 불가
     → 서브클래싱이 정답. `else` 폴백은 cost_estimation으로 떨어짐).
   - 하이퍼파라미터·경로는 `_create_policy` 내부 주입 또는 shadow config(`config._config_cache` 시드).
     **`default.toml`은 수정하지 않는다**(C10: 읽기전용이라 주입 seam 없음 → 캐시 시드로 우회).

3. **이름 규칙 (C11 — 가장 흔한 함정)**:
   - optimizer 이름이 **`_grade_aware`로 끝나야** grade-aware 데이터 흐름이 켜진다
     (`Planner.grade_aware = optimizer.endswith("_grade_aware")`, `app/plan.py:86`;
     `_fetch_inventory`·`_build_state`·`_postprocess_plan`를 토글).
   - grade 조합을 최적화하려면 이름을 `*_grade_aware`로 짓거나 `grade_aware` 프로퍼티를 오버라이드하라.
     미점화 시 baseline과 동일 결과가 나와 "효과 없음"으로 오판할 수 있다(Pre-mortem #3).

4. **검증/비교**:
   - `workspace/backtests/`에 baseline vs 신규 비교 스크립트를 작성한다(compare_strict_worst.py 패턴:
     같은 날짜·데이터로 두 정책을 실행하고 핵심 지표를 비교).
   - 실행: `cd workspace && uv run python backtests/<compare>.py`. 결과 CSV/리포트는 `workspace/outputs/`.
   - 모든 신규 실행 스크립트는 **`sys.dont_write_bytecode = True`로 시작**해 reference에 `__pycache__`가
     쓰이지 않게 한다(C12/AC-P2b: `.gitignore`라 `git status`로 안 잡히는 P1 위반 차단).

5. **회귀 가드**:
   - 원본 트리 불변을 **파일 스냅샷**으로 확인(`git status`만으론 gitignore 사각 — C12).
   - 합성 DB 기준 `Planner.run`이 **None 아님 + 비어있지 않은** plan을 반환하는지 확인(AC-P2a).
   - 작성 후 `/backtest` 또는 `/run-plan <date>`로 동작과 효과를 실측해 보고.
