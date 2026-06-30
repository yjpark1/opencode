# workspace — 에이전트 작업 영역 (쓰기 가능)

opt-plan 에이전트가 **새로 생성하는 모든 코드·산출물**이 여기에 들어간다.
원본(`reference/optimal-production-planning/`)은 **읽기 전용**이며 절대 수정하지 않는다.

## 구조

| 경로 | 용도 |
|------|------|
| `optimizers/` | 신규 optimizer. `app.planner.policy`의 기존 클래스를 **상속**해서 확장 |
| `backtests/`  | 성능 백테스트·평가 비교 스크립트 |
| `outputs/`    | 실행 결과·리포트(html 등). git 추적 제외(재생성 가능) |

## 환경 설정 (최초 1회)

원본을 editable 의존성으로 잡아 `from app... import` 상속이 되게 한다 (원본 소스는 안 건드림):

```bash
cd workspace
uv sync          # ../reference/optimal-production-planning 을 editable로 설치
```

이후 실행:

```bash
uv run python -m optimizers.<모듈>      # 신규 optimizer
uv run python backtests/<스크립트>.py   # 백테스트
```

> 참고: 원본은 `[tool.uv.workspace]` 멤버(`package-bombe` 등)를 가질 수 있다.
> 이 체크아웃에 멤버가 없어 `uv sync`가 막히면, 원본 디렉터리의 기존 env를
> 재사용(`cd ../reference/optimal-production-planning && uv sync`)하고
> `PYTHONPATH`에 `workspace`를 추가하는 방식으로 우회한다.

## 규칙

- 신규 optimizer는 원본을 **복사하지 말고 상속**한다.
- 코드 스타일은 원본 가이드(`reference/.../AGENTS.md`, `CLAUDE.md`)를 따른다 — 타입힌트, print 금지, 단일 책임, 매직넘버 상수화.
