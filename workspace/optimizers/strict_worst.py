"""시나리오 2 데모 — 기존 정책을 상속해 제약을 강화한 신규 optimizer.

원본 app/planner/policy/cost_estimation.py 의 CostEstimationPolicyV4 를 상속하고,
단일 Worst 페어 cap(WORST_PAIR_UNITS)만 2 units(2880)→1 unit(1440)으로 강화한다.
원본 코드는 수정하지 않는다(상속만). V4.__init__ 가 self.WORST_PAIR_UNITS 로
WorstContainingPairCap 을 구성하므로 클래스 속성 1개 오버라이드로 충분하다.
"""
from app.planner.policy import CostEstimationPolicyV4


class CostEstimationV4StrictWorst(CostEstimationPolicyV4):
    """V4 + 단일 Worst 페어 상한을 1 UNIT_SIZE(1440 carrier)로 강화."""

    WORST_PAIR_UNITS = 1  # 기존 2(=2880)에서 강화
