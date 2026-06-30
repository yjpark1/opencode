"""시나리오 1 — 합성 DB로 Planner를 dev 모드로 실행해 plan DataFrame을 반환/출력.

원본을 수정하지 않는다:
- reference 코드는 PYTHONPATH(sys.path)로 import (uv editable 설치 회피 → C4 우회).
- config는 _config_cache 사전 시드로 주입 (app/config/default.toml 미읽기/미수정 → C10).
- cost_quality는 읽기 전용 baseline app/default_table 를 절대경로로 참조.
- DB는 workspace 합성 sqlite. 기존 main.py MCP(deploy 하드코딩/INSERT)는 호출하지 않는다(C9).

usage: uv run python run_plan.py [--date 2026-04-14] [--optimizer cost_estimation_v4_tuned_grade_aware]
"""
import argparse
import sys
import types
from pathlib import Path

# reference를 import해도 __pycache__/*.pyc 가 원본 트리에 쓰이지 않게 한다.
# (.gitignore에 __pycache__/ 가 있어 git status로는 안 잡히는 P1 위반 차단 — C12/AC-P2b)
sys.dont_write_bytecode = True

WORKSPACE = Path(__file__).resolve().parent
REFERENCE = WORKSPACE.parent / "reference" / "optimal-production-planning"
SYNTH_DB = WORKSPACE / "data" / "synthetic_planning.db"
DEFAULT_TABLE_DIR = REFERENCE / "app" / "default_table"   # 읽기 전용 baseline
OUTPUT_DIR = WORKSPACE / "outputs"


def _seed_config(optimizer: str) -> None:
    """parse_args()가 파일 대신 이 namespace를 반환하도록 _config_cache 시드."""
    from app.planner.utils import config
    config.set_active_mode("dev")
    cfg = types.SimpleNamespace(
        estimator="default_table",
        default_table_dir=str(DEFAULT_TABLE_DIR),
        location="local",
        db_path=str(SYNTH_DB),
        in_memory_db=False,
        optimizer=optimizer,
        default_defect_rate=0.005,
        historic_horizon="1w",
        shrinkage_alpha=20,
        shrinkage_baseline_horizon="3m",
    )
    # parse_args 기본 경로/모드와 동일한 키. 시드돼 있으면 load_config 미호출(config.py:28).
    config._config_cache["app/config/default.toml:dev"] = cfg


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", default="2026-04-14")
    parser.add_argument("--optimizer", default="cost_estimation_v4_tuned_grade_aware")
    args = parser.parse_args()

    if not SYNTH_DB.exists():
        print(f"[run_plan] 합성 DB 없음: {SYNTH_DB}\n  먼저: python data/build_synthetic_db.py", file=sys.stderr)
        return 2

    sys.path.insert(0, str(REFERENCE))   # `import app` (원본 수정 없이)
    _seed_config(args.optimizer)

    from app.plan import Planner
    planner = Planner(mode="dev", optimizer=args.optimizer, verbose=False)
    plan = planner.run(args.date)

    if plan is None:
        print("[run_plan] 실패: plan=None (데이터/실현가능성 확인 필요)", file=sys.stderr)
        return 1
    print(f"[run_plan] date={args.date} optimizer={args.optimizer}")
    print(f"[run_plan] rows={len(plan)} cols={list(plan.columns)}")
    print(plan.head(20).to_string(index=False))

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUTPUT_DIR / f"plan_{args.optimizer}@{args.date}.csv"
    plan.to_csv(out, index=False)
    print(f"[run_plan] saved: {out}")
    return 0 if not plan.empty else 1


if __name__ == "__main__":
    raise SystemExit(main())
