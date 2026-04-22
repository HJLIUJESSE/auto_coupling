import json
import os
import shutil
import time
from datetime import datetime
from typing import Callable

import matplotlib.pyplot as plt

from config import (
    DEFAULT_ACTIONS_PATH,
    DEFAULT_AXIS_CONFIG_PATH,
    AxisConfig,
    ensure_default_files,
    load_actions,
    load_axis_config,
)
from opm import MAP300_OPM, PowerMonitor
from stage import StageController


def wait_for_power(monitor, timeout_s=5.0):
    start = time.time()
    while time.time() - start < timeout_s:
        power, ts = monitor.latest()
        if power is not None and (time.time() - ts) < timeout_s:
            return power
        time.sleep(0.05)
    raise RuntimeError("Power monitor timeout")


def search_peak_1d(stage, monitor, cfg: AxisConfig, power_timeout_s=5.0):
    current_pos = stage.positions[cfg.axis_index]
    best_pos = current_pos
    best_power = wait_for_power(monitor, timeout_s=power_timeout_s)
    prev_power = best_power
    direction = 1
    step = cfg.step
    bad_count = 0
    samples = [(current_pos * cfg.unit_nm, best_power)]

    print(f"[{cfg.name}] start pos={current_pos} power={best_power}")

    iters = 0
    while step >= cfg.min_step and iters < cfg.max_iters:
        next_pos = current_pos + direction * step
        if next_pos < 0:
            print(f"[{cfg.name}] next pos < 0, stop and keep best pos={best_pos}")
            break

        stage.move_abs(cfg.axis_index, next_pos)
        time.sleep(cfg.settle_s)
        pwr = wait_for_power(monitor, timeout_s=power_timeout_s)
        delta = pwr - prev_power
        disp_nm = next_pos * cfg.unit_nm
        samples.append((disp_nm, pwr))
        print(
            f"[{cfg.name}] pos={next_pos} ({disp_nm:.2f} nm) power={pwr} delta={delta:.4f}"
        )

        if pwr > best_power:
            best_power = pwr
            best_pos = next_pos
            bad_count = 0
        elif (best_power - pwr) >= cfg.delta_threshold:
            bad_count += 1
        else:
            bad_count = 0

        if bad_count >= cfg.bad_count_threshold:
            step = max(step // 2, cfg.min_step)
            direction = -1 if current_pos > best_pos else 1
            bad_count = 0

        prev_power = pwr
        current_pos = next_pos
        iters += 1

    stage.move_abs(cfg.axis_index, best_pos)
    time.sleep(cfg.settle_s)
    final_pwr = wait_for_power(monitor, timeout_s=power_timeout_s)
    print(
        f"[{cfg.name}] best pos={best_pos} best_power={best_power} "
        f"power_at_best_pos={final_pwr}"
    )
    return best_pos, best_power, samples


def apply_axis_speed(stage, axis_cfg: AxisConfig):
    print(
        f"[{axis_cfg.name}] set speed S={axis_cfg.speed_s} "
        f"F={axis_cfg.speed_f} R={axis_cfg.speed_r}"
    )
    stage.set_speed(
        axis_cfg.axis_index,
        axis_cfg.speed_s,
        axis_cfg.speed_f,
        axis_cfg.speed_r,
    )


def execute_home_axis(stage, axis_cfg: AxisConfig, delay_s: float):
    apply_axis_speed(stage, axis_cfg)
    print(
        f"[{axis_cfg.name}] home axis index={axis_cfg.axis_index}, "
        f"zero_point={axis_cfg.zero_point}, delay_s={delay_s}"
    )
    stage.origin_axis(axis_cfg.axis_index)
    if delay_s > 0:
        time.sleep(delay_s)
    stage.move_abs(axis_cfg.axis_index, axis_cfg.zero_point)
    time.sleep(axis_cfg.settle_s)
    return {
        "axis": axis_cfg.name,
        "axis_index": axis_cfg.axis_index,
        "zero_point": axis_cfg.zero_point,
        "delay_s": delay_s,
        "final_position": stage.positions[axis_cfg.axis_index],
    }


def execute_move_axis_once(stage, axis_cfg: AxisConfig, value: int):
    apply_axis_speed(stage, axis_cfg)
    print(f"[{axis_cfg.name}] move axis index={axis_cfg.axis_index} -> {value}")
    stage.move_abs(axis_cfg.axis_index, value)
    time.sleep(axis_cfg.settle_s)
    return {
        "axis": axis_cfg.name,
        "axis_index": axis_cfg.axis_index,
        "target_value": value,
        "final_position": stage.positions[axis_cfg.axis_index],
    }


def save_search_plot(run_dir, axis_name, samples, unit_nm):
    if not samples:
        return None

    x_values_nm, power_values = zip(*samples)
    x_label = "Displacement (nm)"
    plot_x_values = x_values_nm

    if unit_nm >= 5:
        x_label = "Displacement (um)"
        plot_x_values = [value / 1000.0 for value in x_values_nm]

    fig, ax = plt.subplots(1, 1, figsize=(8, 4.5))
    ax.plot(plot_x_values, power_values, color="C0")
    ax.set_title(axis_name)
    ax.set_xlabel(x_label)
    ax.set_ylabel("Power (dBm)")
    ax.grid(True, alpha=0.3)
    fig.tight_layout()

    safe_name = axis_name.replace("/", "_")
    output_path = os.path.join(run_dir, f"{safe_name}_power_curve.png")
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    return output_path


def get_axis_map(axes: list[AxisConfig]):
    return {axis.name: axis for axis in axes}


def require_axis(axis_map, axis_name: str) -> AxisConfig:
    if axis_name not in axis_map:
        raise KeyError(f"Unknown axis name: {axis_name}")
    return axis_map[axis_name]


def handle_home_axis(action, stage, monitor, axis_cfg, power_timeout_s, run_dir):
    return execute_home_axis(stage, axis_cfg, float(action.get("delay_s", 0)))


def handle_search_peak(action, stage, monitor, axis_cfg, power_timeout_s, run_dir):
    apply_axis_speed(stage, axis_cfg)
    best_pos, best_power, samples = search_peak_1d(
        stage, monitor, axis_cfg, power_timeout_s=power_timeout_s
    )
    plot_path = save_search_plot(run_dir, axis_cfg.name, samples, axis_cfg.unit_nm)
    return {
        "axis": axis_cfg.name,
        "axis_index": axis_cfg.axis_index,
        "best_pos": best_pos,
        "best_power": best_power,
        "sample_count": len(samples),
        "plot_path": plot_path,
        "samples": [
            {"displacement_nm": disp_nm, "power_dbm": power}
            for disp_nm, power in samples
        ],
    }


def handle_move_axis_once(action, stage, monitor, axis_cfg, power_timeout_s, run_dir):
    if "value" not in action:
        raise KeyError(f"Action {action.get('name', 'move_axis_once')} requires 'value'")
    return execute_move_axis_once(stage, axis_cfg, int(action["value"]))


ACTION_HANDLERS: dict[str, Callable] = {
    "home_axis": handle_home_axis,
    "search_peak": handle_search_peak,
    "move_axis_once": handle_move_axis_once,
}


def execute_action(action, stage, monitor, axis_map, power_timeout_s, run_dir):
    action_name = action.get("name", action.get("action_code", "unnamed_action"))
    action_code = action["action_code"]
    axis_name = action.get("axis")
    axis_cfg = require_axis(axis_map, axis_name) if axis_name else None

    print(f"Executing action: {action_name} ({action_code})")

    handler = ACTION_HANDLERS.get(action_code)
    if handler is None:
        raise ValueError(f"Unsupported action code: {action_code}")
    result = handler(action, stage, monitor, axis_cfg, power_timeout_s, run_dir)

    action_result = {
        "name": action_name,
        "action_code": action_code,
        "result": result,
    }
    return action_result


def main():
    ensure_default_files()
    app_cfg, axes = load_axis_config(DEFAULT_AXIS_CONFIG_PATH)
    actions = load_actions(DEFAULT_ACTIONS_PATH)
    axis_map = get_axis_map(axes)

    opm = None
    stage = None
    monitor = None

    try:
        print("Connecting OPM...")
        opm = MAP300_OPM(app_cfg.opm_ip, app_cfg.opm_port, timeout=app_cfg.power_timeout_s)
        print(f"OPM IDN: {opm.query('*IDN?')}")
        opm.write(":SENS:POW:ATIM 0.1")

        print("Connecting stage...")
        stage = StageController(
            app_cfg.stage_port, baud=app_cfg.stage_baud, timeout=app_cfg.power_timeout_s
        )

        monitor = PowerMonitor(
            opm, device=app_cfg.opm_device, interval_s=app_cfg.monitor_interval_s
        )
        monitor.start()

        if app_cfg.origin_all_on_startup:
            print("Origin all axes...")
            stage.origin_all()
            time.sleep(app_cfg.startup_origin_delay_s)

        start_power = wait_for_power(monitor, timeout_s=app_cfg.power_timeout_s)

        run_ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        run_dir = os.path.join(os.getcwd(), run_ts)
        os.makedirs(run_dir, exist_ok=True)
        shutil.copy(DEFAULT_AXIS_CONFIG_PATH, os.path.join(run_dir, DEFAULT_AXIS_CONFIG_PATH.name))
        shutil.copy(DEFAULT_ACTIONS_PATH, os.path.join(run_dir, DEFAULT_ACTIONS_PATH.name))

        action_results = []
        for action in actions:
            action_results.append(
                execute_action(
                    action=action,
                    stage=stage,
                    monitor=monitor,
                    axis_map=axis_map,
                    power_timeout_s=app_cfg.power_timeout_s,
                    run_dir=run_dir,
                )
            )

        end_power = wait_for_power(monitor, timeout_s=app_cfg.power_timeout_s)
        delta_power = end_power - start_power

        summary = {
            "start_power_dbm": start_power,
            "end_power_dbm": end_power,
            "delta_power_db": delta_power,
            "final_positions": {
                axis_cfg.name: stage.positions[axis_cfg.axis_index] for axis_cfg in axes
            },
            "axes": [
                {
                    "name": axis_cfg.name,
                    "axis_index": axis_cfg.axis_index,
                    "zero_point": axis_cfg.zero_point,
                    "speed_s": axis_cfg.speed_s,
                    "speed_f": axis_cfg.speed_f,
                    "speed_r": axis_cfg.speed_r,
                }
                for axis_cfg in axes
            ],
            "actions": action_results,
        }

        results_path = os.path.join(run_dir, "results.json")
        with open(results_path, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)

        print("Final positions:")
        for axis_cfg in axes:
            final_pos = stage.positions[axis_cfg.axis_index]
            print(
                f"{axis_cfg.name} = {final_pos} "
                f"({final_pos * axis_cfg.unit_nm:.2f} nm)"
            )

        print(
            f"Power change: start={start_power:.3f} dBm, "
            f"end={end_power:.3f} dBm, delta={delta_power:.3f} dB"
        )
        print(f"Results saved to: {results_path}")

    except Exception as exc:
        print(f"Error: {exc}")
    finally:
        if monitor:
            monitor.stop()
        if opm:
            opm.close()
        if stage:
            stage.close()


if __name__ == "__main__":
    main()
