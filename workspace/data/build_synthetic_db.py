"""합성 sqlite 시드 빌더 (stdlib만 사용 — 무거운 env 불필요).

Planner(mode='dev')가 쿼리하는 3개 운영 테이블을 workspace 안에 합성으로 만든다.
원본 reference는 읽지도 쓰지도 않는다(스키마는 app/plan.py:201-284에서 도출).
tool_cavity 값은 baseline carrier_combination_qty.csv 의 X/Z 와 겹치게 골라
cost_quality 매칭이 보장되도록 한다(비어있지 않은 plan → AC-P2a, R11).
"""
import sqlite3
from datetime import date as _date
from pathlib import Path

TARGET_DATE = "2026-04-14"
WEEK = 14  # lot_id DP{YY}{WW}.. 의 WW. 2026-W14.
DB_PATH = Path(__file__).resolve().parent / "synthetic_planning.db"

# baseline carrier_combination_qty.csv 에 존재하는 base tool_cavity (cost_quality 매칭 보장).
Z_BASES = ["A1", "A2", "A3"]
X_BASES = ["A1", "A3", "B3", "C4"]
GRADES = ["Best", "Normal", "Worst"]
QTY_PER_LOT = 10000          # carrier 수. 재고 >> 목표 → 실현가능.
TARGET_TOTAL = 5000.0        # planned_quantity.total (목표 생산량, carrier).

PLANNED_TABLE = "actuator_ois_teams_planned_quantity"
X_TABLE = "actuator_ois_teams_x_carrier_raw_material_status"
Z_TABLE = "actuator_ois_teams_z_carrier_raw_material_status"

RAW_DDL = """
CREATE TABLE {name} (
    target_date TEXT,
    latest      INTEGER,
    lot_id      TEXT,
    tool_cavity TEXT,
    grade       TEXT,
    quantity    REAL,
    week        INTEGER
)
"""


def _raw_rows(bases: list[str]) -> list[tuple]:
    """(target_date, latest, lot_id, tool_cavity, grade, quantity, week) 행 생성."""
    rows = []
    seq = 0
    for tc in bases:
        for grade in GRADES:
            seq += 1
            lot_id = f"DP{TARGET_DATE[2:4]}{WEEK:02d}{seq:04d}"  # 예: DP2614 0001
            rows.append((TARGET_DATE, 1, lot_id, tc, grade, float(QTY_PER_LOT), WEEK))
    return rows


def main() -> None:
    # lot_id_to_monday 정합성 사전 확인 (app/planner/utils/env.py:20).
    _date.fromisocalendar(2000 + int(TARGET_DATE[2:4]), WEEK, 1)

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)
    try:
        cur = conn.cursor()
        cur.execute(f"CREATE TABLE {PLANNED_TABLE} (date TEXT, total REAL)")
        cur.execute(f"INSERT INTO {PLANNED_TABLE} (date, total) VALUES (?, ?)", (TARGET_DATE, TARGET_TOTAL))
        for name, bases in ((X_TABLE, X_BASES), (Z_TABLE, Z_BASES)):
            cur.execute(RAW_DDL.format(name=name))
            cur.executemany(
                f"INSERT INTO {name} (target_date, latest, lot_id, tool_cavity, grade, quantity, week) "
                f"VALUES (?, ?, ?, ?, ?, ?, ?)",
                _raw_rows(bases),
            )
        conn.commit()
        x_n = conn.execute(f"SELECT COUNT(*) FROM {X_TABLE}").fetchone()[0]
        z_n = conn.execute(f"SELECT COUNT(*) FROM {Z_TABLE}").fetchone()[0]
    finally:
        conn.close()
    print(f"[build_synthetic_db] {DB_PATH}")
    print(f"  {PLANNED_TABLE}: date={TARGET_DATE} total={TARGET_TOTAL}")
    print(f"  {X_TABLE}: {x_n} rows (bases={X_BASES})")
    print(f"  {Z_TABLE}: {z_n} rows (bases={Z_BASES})")


if __name__ == "__main__":
    main()
