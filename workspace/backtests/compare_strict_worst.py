"""시나리오 3 데모 — baseline(v4_tuned_grade_aware) vs 신규 상속 optimizer 비교.

같은 날짜/데이터로 두 정책을 돌려 단일 Worst 페어 상한 강화 효과를 본다.
원본 미수정: sys.path import + _config_cache 시드 + dont_write_bytecode + 읽기전용 baseline.
usage: uv run python backtests/compare_strict_worst.py
"""
import sys
import types
from pathlib import Path

sys.dont_write_bytecode = True  # reference에 __pycache__ 쓰지 않게 (P1/C12)

WORKSPACE = Path(__file__).resolve().parent.parent
REFERENCE = WORKSPACE.parent / "reference" / "optimal-production-planning"
sys.path.insert(0, str(REFERENCE))   # `import app`
sys.path.insert(0, str(WORKSPACE))   # `import optimizers`

from app.planner.utils import config

config.set_active_mode("dev")
config._config_cache["app/config/default.toml:dev"] = types.SimpleNamespace(
    estimator="default_table",
    default_table_dir=str(REFERENCE / "app" / "default_table"),
    location="local",
    db_path=str(WORKSPACE / "data" / "synthetic_planning.db"),
    in_memory_db=False,
    default_defect_rate=0.005,
    optimizer="cost_estimation_v4_tuned_grade_aware",
    historic_horizon="1w",
    shrinkage_alpha=20,
    shrinkage_baseline_horizon="3m",
)

from app.plan import Planner

from optimizers.demo_planner import DemoPlanner, DEMO_OPTIMIZER

DATE = "2026-04-14"
BASELINE = "cost_estimation_v4_tuned_grade_aware"


def _worst_pair_max(plan) -> float:
    """단일 Worst 페어(z 또는 x grade가 Worst)의 최대 quantity."""
    if plan is None or plan.empty:
        return 0.0
    mask = (plan["z_carrier_grade"] == "Worst") | (plan["x_carrier_grade"] == "Worst")
    return float(plan.loc[mask, "quantity"].max()) if mask.any() else 0.0


def _summary(name, plan) -> None:
    if plan is None:
        print(f"[{name}] plan=None"); return
    total = float(plan["quantity"].sum())
    print(f"\n=== {name} ===")
    print(f"rows={len(plan)} total_qty={total:.0f} worst_pair_max={_worst_pair_max(plan):.0f}")
    print(plan.to_string(index=False))


def main() -> int:
    base_plan = Planner(mode="dev", optimizer=BASELINE, verbose=False).run(DATE)
    demo_plan = DemoPlanner(mode="dev", optimizer=DEMO_OPTIMIZER, verbose=False).run(DATE)

    _summary(f"BASELINE {BASELINE}", base_plan)
    _summary(f"DEMO {DEMO_OPTIMIZER}", demo_plan)

    print("\n=== 비교 ===")
    print(f"단일 Worst 페어 최대 quantity: baseline={_worst_pair_max(base_plan):.0f}  demo={_worst_pair_max(demo_plan):.0f}")
    print("(데모는 cap을 2880→1440으로 강화 → demo 값이 ≤1440 이면 제약이 반영된 것)")

    out_dir = WORKSPACE / "outputs"
    out_dir.mkdir(parents=True, exist_ok=True)
    if demo_plan is not None:
        demo_plan.to_csv(out_dir / f"plan_{DEMO_OPTIMIZER}@{DATE}.csv", index=False)
    return 0 if (demo_plan is not None and not demo_plan.empty) else 1


if __name__ == "__main__":
    raise SystemExit(main())
