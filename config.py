import json
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any


DEFAULT_AXIS_CONFIG_PATH = Path("axis_config.json")
DEFAULT_ACTIONS_PATH = Path("actions.json")


@dataclass
class AxisConfig:
    axis_index: int
    name: str
    zero_point: int
    step: int
    min_step: int
    unit_nm: float
    settle_s: float = 1.0
    max_iters: int = 100
    delta_threshold: float = 0.01
    bad_count_threshold: int = 2
    speed_s: int = 2000
    speed_f: int = 20000
    speed_r: int = 200


@dataclass
class AppConfig:
    opm_ip: str
    opm_port: int
    opm_device: int
    stage_port: str
    stage_baud: int
    power_timeout_s: float = 5.0
    monitor_interval_s: float = 0.2
    origin_all_on_startup: bool = False
    startup_origin_delay_s: float = 5.0


def _coerce_dataclass(data: dict[str, Any], cls):
    allowed = {field.name for field in fields(cls)}
    filtered = {key: value for key, value in data.items() if key in allowed}
    return cls(**filtered)


def default_app_config() -> AppConfig:
    return AppConfig(
        opm_ip="169.254.212.108",
        opm_port=8203,
        opm_device=1,
        stage_port="COM3",
        stage_baud=38400,
    )


def default_axes() -> list[AxisConfig]:
    return [
        AxisConfig(
            axis_index=1,
            name="X Axis",
            zero_point=0,
            step=1000,
            min_step=10,
            unit_nm=9.15,
            delta_threshold=2.0,
        ),
        AxisConfig(
            axis_index=2,
            name="Y Axis",
            zero_point=0,
            step=1000,
            min_step=10,
            unit_nm=9.6,
            delta_threshold=2.0,
        ),
        AxisConfig(
            axis_index=3,
            name="Z Axis",
            zero_point=0,
            step=1000,
            min_step=10,
            unit_nm=1.0,
            delta_threshold=2.0,
        ),
        AxisConfig(
            axis_index=4,
            name="Pitch Axis",
            zero_point=0,
            step=1000,
            min_step=10,
            unit_nm=1.0,
            delta_threshold=2.0,
        ),
        AxisConfig(
            axis_index=5,
            name="Roll Axis",
            zero_point=0,
            step=1000,
            min_step=10,
            unit_nm=1.0,
            delta_threshold=2.0,
        ),
        AxisConfig(
            axis_index=6,
            name="Fine Rotation Axis",
            zero_point=0,
            step=1000,
            min_step=100,
            unit_nm=1.0,
            delta_threshold=2.0,
        ),
        AxisConfig(
            axis_index=0,
            name="Coarse Rotation Axis",
            zero_point=0,
            step=1000,
            min_step=100,
            unit_nm=1.0,
            delta_threshold=2.0,
        ),
    ]


def default_axis_config_payload() -> dict[str, Any]:
    return {
        "app": asdict(default_app_config()),
        "axes": [asdict(axis) for axis in default_axes()],
    }


def default_actions_payload() -> dict[str, Any]:
    """
    預設action code參數
    """
    return {
        "actions": [
            {
                "name": "Home Coarse Rotation Axis",
                "action_code": "home_axis",
                "axis": "Coarse Rotation Axis",
                "delay_s": 10,
            },
            {
                "name": "Home X Axis",
                "action_code": "home_axis",
                "axis": "X Axis",
                "delay_s": 0,
            },
            {
                "name": "Home Y Axis",
                "action_code": "home_axis",
                "axis": "Y Axis",
                "delay_s": 0,
            },
            {
                "name": "Home Z Axis",
                "action_code": "home_axis",
                "axis": "Z Axis",
                "delay_s": 0,
            },
            {
                "name": "Home Pitch Axis",
                "action_code": "home_axis",
                "axis": "Pitch Axis",
                "delay_s": 0,
            },
            {
                "name": "Home Roll Axis",
                "action_code": "home_axis",
                "axis": "Roll Axis",
                "delay_s": 0,
            },
            {
                "name": "Home Fine Rotation Axis",
                "action_code": "home_axis",
                "axis": "Fine Rotation Axis",
                "delay_s": 0,
            },
            {
                "name": "Search Peak on X Axis",
                "action_code": "search_peak",
                "axis": "X Axis",
            },
            {
                "name": "Search Peak on Y Axis",
                "action_code": "search_peak",
                "axis": "Y Axis",
            },
            {
                "name": "Search Peak on Z Axis",
                "action_code": "search_peak",
                "axis": "Z Axis",
            },
            {
                "name": "Search Peak on Pitch Axis",
                "action_code": "search_peak",
                "axis": "Pitch Axis",
            },
            {
                "name": "Search Peak on Roll Axis",
                "action_code": "search_peak",
                "axis": "Roll Axis",
            },
            {
                "name": "Search Peak on Fine Rotation Axis",
                "action_code": "search_peak",
                "axis": "Fine Rotation Axis",
            },
        ]
    }


def ensure_default_files(
    axis_config_path: Path = DEFAULT_AXIS_CONFIG_PATH,
    actions_path: Path = DEFAULT_ACTIONS_PATH,
):
    if not axis_config_path.exists():
        axis_config_path.write_text(
            json.dumps(default_axis_config_payload(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    if not actions_path.exists():
        actions_path.write_text(
            json.dumps(default_actions_payload(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


def load_axis_config(axis_config_path: Path = DEFAULT_AXIS_CONFIG_PATH):
    payload = json.loads(axis_config_path.read_text(encoding="utf-8"))
    app_cfg = _coerce_dataclass(payload["app"], AppConfig)
    axes = [_coerce_dataclass(axis_data, AxisConfig) for axis_data in payload["axes"]]
    return app_cfg, axes


def load_actions(actions_path: Path = DEFAULT_ACTIONS_PATH) -> list[dict[str, Any]]:
    payload = json.loads(actions_path.read_text(encoding="utf-8"))
    return payload.get("actions", [])
