# Phase 3 설계노트 — docs-retrieval MCP (구현 X, 설계만)

생산계획 도메인 Q&A 의 grounding 을 강화하기 위한 **문서 검색(docs-retrieval) MCP** 설계.
이 문서는 **설계만** 한다 — 코드는 작성하지 않는다. 실제 착수는 plan §4 Phase 3 게이트
(3.1 직접 파일+references 로 충분성 평가 → 3.2 부족 시에만 구현) 통과 후.

## 0. 전제 / 게이트

- **언제 만드나(3.1 게이트)**: 현재는 `.opencode/opencode.jsonc` `references.opt-prod-plan`
  + 에이전트의 직접 파일 읽기로 grounding 한다. 문서량이 작아(문서 ~13개, 아래 §2) 우선
  이걸로 `golden_questions.md` 골든셋을 돌려본다. **근거 검색 실패/누락이 반복될 때만**
  3.2 로 진행한다(plan §4 Phase 3.1→3.2).
- **C9 와 무관**: 이건 **검색용** MCP다. 기존 `main.py` 의 plan-실행 MCP
  (`optimal_production_plan`, deploy 하드코딩·INSERT·무반환 — plan §3 C9)와 전혀 다르며
  그것을 재사용하지 않는다. 재사용하는 건 **fastmcp 스택뿐**.
- **원본 불변**: MCP 서버 코드·인덱스·캐시는 전부 `workspace/` 아래. `reference/` 는
  읽기 전용으로 인덱싱만 한다. import 시 `sys.dont_write_bytecode = True`(C12).

## 1. 스택 (원본 fastmcp 재사용)

원본이 이미 `fastmcp==2.14.5` 에 의존하므로 동일 스택을 쓴다(신규 무거운 설치 회피).
- 근거: `reference/optimal-production-planning/main.py:1` (`from fastmcp import FastMCP, Context`),
  `main.py:10` (`mcp = FastMCP("opt_prod_plan")`),
  `reference/optimal-production-planning/pyproject.toml:19` / `requirements.txt:8` (`fastmcp==2.14.5`).
- 서버 위치(설계): `workspace/mcp/docs_server.py` — `FastMCP("opt-prod-plan-docs")`.
  `@mcp.tool()` 데코레이터 패턴은 `main.py:89` 와 동일.
- 의존성은 `workspace/pyproject.toml` 의 editable 설치로 끌어오는 fastmcp 를 재사용
  (별도 install 금지 — plan 절대규칙).

## 2. 무엇을 인덱싱하나 (코퍼스)

전부 `reference/optimal-production-planning/` 의 **읽기 전용** 마크다운/주석. 우선순위:

| 우선 | 경로 | 내용 |
|---|---|---|
| 1 | `docs/problem.md` | 문제 정의·수리모형·상수(UNIT_SIZE 등)·LP vs MILP |
| 1 | `docs/policies.md` | 정책 3종 비교, V1→V4 진화, term 구성 |
| 1 | `docs/evaluation.md` | 메트릭 정의, sweep 결과, 핵심 제약(cap/ban) |
| 1 | `model.md` | ILP/ILPv3 목적함수·제약 수식 |
| 2 | `docs/architecture.md`, `docs/ml-pipeline.md`, `docs/run.md`, `docs/index.md` | 구조·ML·실행 |
| 2 | `CLAUDE.md`, `AGENTS.md`, `README.md`, `task.md` | 컴포넌트 맵, composable terms, 스타일 |
| 3 | `app/planner/policy/milp.md` | solver/term 상세 |
| 3 | docstring 추출(선택) | `app/plan.py`, `app/planner/policy/*.py` 함수 docstring |

청킹(설계): 마크다운 **헤딩(`##`/`###`) 단위** 청크, 표는 통째로 1청크 유지(분할 시
의미 손상). 각 청크 메타에 `{source_path, heading_path, line_start, line_end}` 보존 →
답변이 `golden_questions.md` 채점 규칙대로 **경로+라인 인용**을 낼 수 있게 한다.

검색 방식(설계, 경량 우선): 문서량이 작아 1차는 **BM25/키워드 + 헤딩 가중** 으로 충분.
임베딩은 정확도 부족이 측정될 때만 추가(과설계 회피). 인덱스 산출물은
`workspace/mcp/index/` 에 저장(reference 밖).

## 3. 어떤 tool 을 노출하나 (전부 read-only)

| tool | 입력 | 출력 | 비고 |
|---|---|---|---|
| `docs_search(query, k=5)` | 질의문, top-k | `[{source_path, heading_path, line_start, line_end, snippet, score}]` | 핵심. 경로+라인 포함 |
| `docs_get(source_path, line_start?, line_end?)` | 경로(+범위) | 원문 청크 | 검색 후 정확 인용용 |
| `docs_list()` | — | 인덱싱된 문서·헤딩 목록 | 커버리지 확인 |

원칙:
- **write tool 없음**. plan-실행/DB-INSERT 류 절대 노출 금지(C9 회귀 방지).
- 경로는 항상 repo 루트 기준 상대경로로 반환(에이전트 인용 일관성).
- `source_path` 화이트리스트는 `reference/optimal-production-planning/{docs,*.md,app/**.md}`
  로 제한(임의 파일 노출 방지).

## 4. opencode 에 등록하는 법 (`.opencode/opencode.jsonc`)

현재 `mcp: {}` 비어있음(`/.opencode/opencode.jsonc:19`). local stdio MCP 로 등록(설계 예시):

```jsonc
"mcp": {
  "opt-prod-plan-docs": {
    "type": "local",
    "command": ["uv", "run", "python", "workspace/mcp/docs_server.py"],
    "enabled": true
  }
}
```
- 등록 후 `opt-plan` 에이전트가 `docs_search`/`docs_get` 으로 grounding.
- 권한: `opt-plan.md` 의 `bash` 가 `ask` 라 MCP 프로세스 기동도 게이트됨 — 필요 시
  workspace 한정 실행만 allow 로 좁힌다(plan §4.3, deny 계층 약화 금지).
- 검증: `bun dev` 후 에이전트에서 tool 로드 확인(plan §4.4, `bun install` 선행 필요 — C7).

## 5. 수용 기준 / 검증 (구현 단계에서)

- **AC-P3(plan §5)**: `golden_questions.md` 15문에 대해 `docs_search` top-5 안에
  기대 근거 경로가 포함되는 비율 ≥ 목표(초기 ≥ 0.8). 미달 시에만 임베딩 추가(§2).
- 원본 무결성: 인덱싱이 `reference/` 에 아무 파일도 쓰지 않음
  (`regression_guard.md` A 의 파일 스냅샷 diff).
- 격리: 인덱스·캐시·`.venv` 가 전부 `workspace/` 안.

## 6. 비목표 (이 단계에서 안 하는 것)

- plan 실행/DB 접근 MCP (= 기존 main.py, C9). 절대 재현하지 않음.
- 임베딩/벡터DB 선도입(문서량 작음 — 측정 후 결정).
- 용어집/FAQ 자동생성(plan §4 Phase 3.3, 별도 후속).
- 원본 `app/` 코드 수정으로 인덱싱 hook 삽입(P1 위반).
