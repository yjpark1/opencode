# 사용자 매뉴얼 — 생산계획 도메인 에이전트 (opencode 튜닝본)

이 저장소는 opencode(오픈소스 AI 코딩 에이전트)를 **설정 레벨에서만 튜닝**해, LG이노텍
actuator OIS 공정의 Z/X-carrier MILP 생산계획 시스템(`reference/optimal-production-planning`)을
도메인으로 하는 **코딩 + Q&A 에이전트**로 만든 것입니다.

- 코어(`packages/`)는 수정하지 않습니다. 튜닝은 `.opencode/` + `workspace/`에만 있습니다.
- 원본(`reference/`)은 **읽기 전용**입니다. 신규 작업물은 전부 `workspace/`에 둡니다.
- 개발 규약/아키텍처 요약은 [CLAUDE.md](./CLAUDE.md), 상세 계획은 `.omc/plans/`를 참고하세요.

---

## 1. 개요

| 항목 | 내용 |
|------|------|
| 목적 | 생산계획 도메인의 ① 계획 실행 ② 신규 optimizer 개발 ③ 백테스트 비교 ④ 도메인 Q&A |
| 에이전트 | `opt-plan` (`.opencode/agent/opt-plan.md`) — primary, Tab으로 선택 |
| 원본 | `reference/optimal-production-planning` (git submodule, 읽기 전용) |
| 작업 영역 | `workspace/` (optimizers/ · backtests/ · outputs/ · data/ · eval/) |
| 로컬 데이터 | **합성 시드 DB** (실데이터 실행은 DB 접근되는 배포환경 몫 → §9) |

---

## 2. 사전 요구사항

- **uv** (Python 패키지 매니저) — `workspace/` 실행 환경용
- **Python 3.13** (uv가 자동 확보; `workspace/pyproject.toml`은 `>=3.12,<3.14`)
- **opencode** 실행 수단 (둘 중 하나):
  - 설치형 `opencode` 바이너리 (운영 권장)
  - 소스 실행: 루트에서 `bun install` 후 `bun dev .` (개발용)
- **reference submodule 접근**: `gitlab.lgresearch.ai:yj.park/optimal-production-planning.git`에
  대한 git 접근 권한(SSH)

---

## 3. 셋업

### 3.1 클론 (submodule 포함)

```bash
# 신규 클론
git clone --recurse-submodules <this-repo-url>

# 이미 클론했다면 submodule 초기화
git submodule update --init reference/optimal-production-planning
```

### 3.2 워크스페이스 실행 환경

```bash
cd workspace
uv sync          # pandas/numpy/cvxpy/pyscipopt/scikit-learn/sqlalchemy/xgboost (Python 3.13)
```

> `uv sync`가 실패하면 §8 트러블슈팅 참고.

### 3.3 합성 시드 DB 빌드 (최초 1회)

```bash
cd workspace && python data/build_synthetic_db.py
```

→ `workspace/data/synthetic_planning.db`에 Planner가 쿼리하는 3개 운영 테이블
(`actuator_ois_teams_planned_quantity`, `_x/_z_carrier_raw_material_status`)을 시딩합니다.
`tool_cavity`는 baseline `app/default_table`의 X/Z와 겹치게 골라 cost_quality 매칭과
비어있지 않은 plan을 보장합니다. **reference는 읽지도 쓰지도 않습니다.** (재생성 가능 → git 추적 제외)

---

## 4. 운영 (사용법)

루트에서 opencode를 실행하고(실행 방법은 [§2 사전 요구사항](#2-사전-요구사항)) **Tab으로 `opt-plan` 에이전트**를 선택한 뒤, 아래 슬래시 커맨드를 씁니다.

| 커맨드 | 동작 | 파일 |
|--------|------|------|
| `/run-plan <YYYY-MM-DD>` | 해당 날짜 생산계획 실행 + 도메인 해석 (미지정 시 `2026-04-14`) | `.opencode/command/run-plan.md` |
| `/backtest` | baseline vs 상속 신규 optimizer 비교 실행·해석 | `.opencode/command/backtest.md` |
| `/new-optimizer <제약/기능>` | 기존 policy 상속한 신규 optimizer 스캐폴딩 | `.opencode/command/new-optimizer.md` |

직접 스크립트 실행(에이전트 없이):

```bash
cd workspace
uv run python run_plan.py --date 2026-04-14
uv run python run_plan.py --date 2026-04-14 --optimizer cost_estimation_v4_tuned_grade_aware
uv run python backtests/compare_strict_worst.py
```

`run_plan.py` 결과는 `workspace/outputs/plan_*.csv`에 저장됩니다.

### 신규 optimizer 개발 패턴 (시나리오 2)

원본 `app/`을 수정하지 않고 **상속**으로 확장합니다 (참조: `workspace/optimizers/strict_worst.py`,
`workspace/optimizers/demo_planner.py`).

1. `workspace/optimizers/<name>.py` — `from app.planner.policy import CostEstimationPolicyV4` 상속,
   최소 변경만 오버라이드(예: 클래스 속성 1개, 또는 `terms` 구성).
2. `workspace/optimizers/<name>_planner.py` — `Planner`를 상속해 `_create_policy` 오버라이드로
   신규 이름만 디스패치, 나머지는 `super()`에 위임 (원본 `_create_policy`는 하드코딩 if/elif라
   원본 수정 없이는 등록 불가).
3. **이름은 `_grade_aware`로 끝나야** grade-aware 데이터 흐름이 켜집니다
   (`Planner.grade_aware = optimizer.endswith("_grade_aware")`). 안 맞추면 baseline과 동일 결과가
   나와 "효과 없음"으로 오판하기 쉽습니다.
4. `workspace/backtests/`에 baseline 대비 비교 스크립트를 작성해 효과를 실측합니다.

---

## 5. 원본 보호 모델 (3계층)

원본(`reference/`)을 누적 사용에도 안전하게 유지하는 방어:

1. **opencode 권한** — `opt-plan` 에이전트는 `edit`을 `"*": deny` → `"workspace/**": allow`로
   설정(`.opencode/agent/opt-plan.md`). 경로는 루트 상대로 매칭되고 `*`가 `/`를 넘어 매칭되며
   마지막 규칙이 우선이라, `reference/**`·`packages/**`·`.opencode/**`는 편집 차단, `workspace/**`만 허용.
   (이 권한은 opt-plan 에이전트에만 적용 → 기본 build 에이전트로 opencode 자체 개발은 그대로 가능)
2. **git** — reference는 submodule로 특정 커밋에 핀. 무슨 일이 있어도 복구 가능.
3. **bash `ask` + `sys.dont_write_bytecode`** — bash는 권한 우회 쓰기 벡터라 확인 후 실행하고,
   workspace 스크립트는 reference import 시 `__pycache__`가 원본에 쓰이지 않게 합니다.

> **검증은 파일 스냅샷으로**: `.gitignore`에 `__pycache__/`·`app/default_table_live/`가 있어
> `git status`만으로는 원본 쓰기를 못 잡습니다. 파일 수/존재로 확인하세요.

---

## 6. 도메인 요약

상세는 `reference/optimal-production-planning/`의 `model.md`, `AGENTS.md`, `docs/` 참고.

- **ILPSolver(terms=[...])** 합성 구조. 각 term은 `ObjectiveTerm` 프로토콜
  (QualityCost, ProductionMaximize, GradePref, WorstWorstBan, WorstContainingPairCap, …).
- **grade-aware(V4GA)**: `tool_cavity`를 `TC__Grade`(Best/Normal/Worst) 복합키로 분리해
  ILP가 grade 조합을 직접 최적화.
- **결정변수** `y[i,j]` = z×x 페어링 unit 수, `UNIT_SIZE=1440` carrier.
- **Planner.run(date)**: `_create_policy → _fetch_target_production → _fetch_inventory →
  _build_state → _optimize → _postprocess_plan`.
- 출력 컬럼(grade-aware): `z_carrier, z_carrier_week, z_carrier_grade, x_carrier,
  x_carrier_week, x_carrier_grade, quantity, error_rates`. `z_carrier`/`x_carrier`에는 `__`가 없습니다.

---

## 7. 브랜치 / 개발 전략

이 저장소는 **두 브랜치를 분리**해 관리합니다:

| 브랜치 | 역할 |
|--------|------|
| `dev` | upstream opencode 동기화용. **커스터마이즈 커밋을 올리지 않습니다** (`origin/dev` 청정 유지). |
| `prodplan-agent-setup` | 커스터마이즈 전용 장기 브랜치. 모든 도메인 튜닝 커밋이 여기에. |

### upstream opencode 변경 흡수 (주기적 rebase)

```bash
git fetch origin
git checkout prodplan-agent-setup
git rebase origin/dev          # 커스터마이즈를 최신 opencode 위로 재적용
```

충돌은 `.opencode/`·`workspace/`·`reference`(gitlink)에서만 발생할 수 있습니다.

### reference(원본) submodule 핀 갱신

원본 gitlab 저장소가 갱신되면:

```bash
git -C reference/optimal-production-planning fetch
git -C reference/optimal-production-planning checkout <new-commit-or-branch>
git add reference/optimal-production-planning      # 새 핀을 superproject에 기록
git commit -m "chore: bump reference submodule pin"
```

> push 및 외부 공개는 명시적으로 결정할 때만 합니다(기본은 로컬).

---

## 8. 트러블슈팅

| 증상 | 원인 / 해결 |
|------|-------------|
| `plan=None`, exit 1 (plan 행 미출력) | **데이터 부재/실현불가의 침묵 실패** — 예외 아님(`app/plan.py:99-100, 209-211`). 합성 DB 미빌드, 해당 날짜 행 없음, 재고<목표(infeasible)를 의심. 코드 버그 아님. |
| exit 2 `합성 DB 없음` | `cd workspace && python data/build_synthetic_db.py` 선행 |
| traceback(예외) 출력 | solver 단계 실패의 `raise`(`app/plan.py:337`) — None(침묵)과 구분. solver/term 구성 문제. |
| `ModuleNotFoundError: xgboost` | `app` import 체인에 **xgboost 필요**(torch 아님 — `quality_predictor.py`를 `model/__init__.py` try/except가 삼킴). `uv add xgboost`. |
| `uv sync` 실패 | reference의 `[tool.uv.workspace]` members 부재 때문이면, workspace는 reference를 editable 설치하지 않고 PYTHONPATH로 import하므로 무관. 그래도 실패하면 워크스페이스 deps만 직접 설치. |
| 신규 optimizer 효과 없음(baseline과 동일) | optimizer 이름이 `_grade_aware`로 끝나는지 확인(§4 grade-aware 점화). 또는 합성 재고가 목표보다 충분해 제약이 비구속일 수 있음. |
| reference가 더럽혀짐 | `git -C reference/optimal-production-planning status`로 확인 후 `git submodule update --checkout`으로 핀 복구. 스크립트에 `sys.dont_write_bytecode=True` 누락 시 `__pycache__` 발생. |
| `git status`는 깨끗한데 원본이 의심 | gitignore 사각(§5). `find reference -name __pycache__` 등 파일 스냅샷으로 확인. |

> ⚠️ 원본 `main.py`의 MCP 툴(`optimal_production_plan`)은 **호출하지 마세요**: `Planner(mode="deploy")`
> 하드코딩이라 로컬에서 비기능이고, 무조건 DB INSERT + plan 미반환입니다. 로컬 계획은 항상
> `workspace/run_plan.py` 경로를 씁니다.

---

## 9. 한계 / 범위

- **로컬 = 합성 데이터**: 파이프라인·optimizer 개발·백테스트 방법론·Q&A 검증용입니다.
  계획값 자체는 합성이라 실제 운영 수치가 아닙니다.
- **실데이터 "오늘 계획"**: 운영 DB(`actuator_ois_teams_*`)는 로컬에 없으며, DB 접근이 되는
  **배포환경**에서 실행합니다.
- 합성 DB는 단일 날짜·소수 carrier 기준입니다. 다중 날짜 walk-forward 백테스트가 필요하면
  `workspace/data/build_synthetic_db.py`를 확장하세요(실현가능성 유지).

---

## 부록 — 디렉터리 요약

```
.opencode/agent/opt-plan.md         # 도메인 에이전트(권한·실행절차)
.opencode/command/{run-plan,backtest,new-optimizer}.md
reference/optimal-production-planning/   # 원본(읽기전용 submodule)
workspace/
├── run_plan.py                     # 시나리오 1 실행 경로
├── data/build_synthetic_db.py      # 합성 DB 빌더
├── optimizers/                     # 상속 신규 optimizer
├── backtests/                      # 비교 스크립트
├── eval/                           # 골든셋·회귀가드·Phase3 설계노트
└── outputs/                        # 실행 결과(추적 제외)
CLAUDE.md                           # 아키텍처·규약 요약
```
