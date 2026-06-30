"""신규 optimizer를 원본 수정 없이 등록하는 Planner 서브클래스.

원본 app/plan.py 의 Planner._create_policy 는 하드코딩 if/elif 라 신규 optimizer
이름을 원본 수정 없이 등록할 수 없다(C1). 대신 workspace에서 Planner 를 상속해
_create_policy 를 오버라이드한다. 신규 이름만 처리하고 나머지는 super()에 위임.

optimizer 이름이 `_grade_aware` 로 끝나야 grade-aware 데이터 흐름이 켜진다
(Planner.grade_aware = optimizer.endswith("_grade_aware"), app/plan.py:86 — C11).
"""
from app.plan import Planner, create_estimator
from app.planner.policy.terms import MinUnitsHard

from optimizers.strict_worst import CostEstimationV4StrictWorst

DEMO_OPTIMIZER = "cost_estimation_v4_strict_worst_grade_aware"


class DemoPlanner(Planner):
    def _create_policy(self):
        if self.optimizer != DEMO_OPTIMIZER:
            return super()._create_policy()
        # 원본 v4_tuned 분기(app/plan.py:175-192)와 동일 구성, 정책 클래스만 교체.
        estimator = create_estimator(self.args.estimator)
        policy = CostEstimationV4StrictWorst(
            w1=100.0, w2=1.0, w3=1000.0,
            w4_safe_bonus=5.0, w5_mask_penalty=1_000_000.0,
            w_age=0.0, w_stroke=10.0, w_grade=10.0,
            maxstroke_horizon="1m",
            estimator=estimator, max_production=self.max_production,
            lower_bound_rate=1.0,
        )
        policy.terms.append(MinUnitsHard(relax_on_fallback=False))
        return policy
