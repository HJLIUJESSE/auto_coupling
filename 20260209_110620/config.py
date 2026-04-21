from dataclasses import dataclass


@dataclass
class AxisSearchConfig:
    axis_index: int
    name: str
    step: int
    min_step: int
    unit_nm: float
    settle_s: float = 1.0
    max_iters: int = 100
    delta_threshold: float = 0.01
    bad_count_threshold: int = 2


X_AXIS = AxisSearchConfig(
    axis_index=1,
    name="X (Axis2)",
    step=1000,
    min_step=10,
    unit_nm=9.15,
    delta_threshold=2, 
)

Y_AXIS = AxisSearchConfig(
    axis_index=2,
    name="Y (Axis3)",
    step=1000,
    min_step=10,
    unit_nm=9.6,
    delta_threshold=2,
)

R_AXIS = AxisSearchConfig(
    axis_index=0,
    name="R (Axis1)",
    step=1000, 
    min_step=100,
    unit_nm=1.0,
    delta_threshold=2.0,
)
