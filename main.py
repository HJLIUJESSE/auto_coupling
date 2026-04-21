import os
import shutil
import time
from datetime import datetime

import matplotlib.pyplot as plt

from config import AxisSearchConfig, R_AXIS, X_AXIS, Y_AXIS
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


def search_peak_1d(stage, monitor, cfg: AxisSearchConfig):
    current_pos = stage.positions[cfg.axis_index]
    best_pos = current_pos
    best_power = wait_for_power(monitor)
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
        pwr = wait_for_power(monitor)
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
    final_pwr = wait_for_power(monitor)
    print(
        f"[{cfg.name}] best pos={best_pos} best_power={best_power} "
        f"power_at_best_pos={final_pwr}"
    )
    return best_pos, best_power, samples


def main():
    opm_ip = "169.254.212.108"
    opm_port = 8203
    opm_device = 1

    stage_port = "COM3"
    stage_baud = 38400

    opm = None
    stage = None
    monitor = None

    try:
        print("Connecting OPM...")
        opm = MAP300_OPM(opm_ip, opm_port, timeout=5)
        print(f"OPM IDN: {opm.query('*IDN?')}")
        opm.write(":SENS:POW:ATIM 0.1")

        print("Connecting stage...")
        stage = StageController(stage_port, baud=stage_baud, timeout=5)

        monitor = PowerMonitor(opm, device=opm_device, interval_s=0.2)
        monitor.start()

        print("Origin all axes...")
        stage.origin_all()
        time.sleep(5.0)

        start_power = wait_for_power(monitor)

        run_ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        run_dir = os.path.join(os.getcwd(), run_ts)
        os.makedirs(run_dir, exist_ok=True)
        shutil.copy("config.py", os.path.join(run_dir, "config.py"))

        x_pos, x_best, x_samples = search_peak_1d(stage, monitor, X_AXIS)
        y_pos, y_best, y_samples = search_peak_1d(stage, monitor, Y_AXIS)
        r_pos, r_best, r_samples = search_peak_1d(stage, monitor, R_AXIS)

        stage.move_abs(X_AXIS.axis_index, x_pos)
        stage.move_abs(Y_AXIS.axis_index, y_pos)
        stage.move_abs(R_AXIS.axis_index, r_pos)
        time.sleep(max(X_AXIS.settle_s, Y_AXIS.settle_s, R_AXIS.settle_s))

        print("Final positions:")
        print(f"X (Axis2) = {x_pos} ({x_pos * X_AXIS.unit_nm:.2f} nm)")
        print(f"Y (Axis3) = {y_pos} ({y_pos * Y_AXIS.unit_nm:.2f} nm)")
        print(f"R (Axis1) = {r_pos}")

        end_power = wait_for_power(monitor)
        delta_power = end_power - start_power
        print(
            f"Power change: start={start_power:.3f} dBm, "
            f"end={end_power:.3f} dBm, delta={delta_power:.3f} dB"
        )
        print(f"Power at final best positions: {end_power:.3f} dBm")

        x_nm, x_pwr = zip(*x_samples)
        y_nm, y_pwr = zip(*y_samples)
        r_nm, r_pwr = zip(*r_samples)
        x_um = [v / 1000.0 for v in x_nm]
        y_um = [v / 1000.0 for v in y_nm]

        fig, axes = plt.subplots(3, 1, figsize=(10, 9), sharex=False)
        axes[0].plot(x_um, x_pwr, color="C0")
        axes[0].set_title("X (Axis2)")
        axes[0].set_xlabel("Displacement (um)")
        axes[0].set_ylabel("Power (dBm)")
        axes[0].grid(True, alpha=0.3)

        axes[1].plot(y_um, y_pwr, color="C1")
        axes[1].set_title("Y (Axis3)")
        axes[1].set_xlabel("Displacement (um)")
        axes[1].set_ylabel("Power (dBm)")
        axes[1].grid(True, alpha=0.3)

        axes[2].plot(r_nm, r_pwr, color="C2")
        axes[2].set_title("R (Axis1)")
        axes[2].set_xlabel("Displacement (nm)")
        axes[2].set_ylabel("Power (dBm)")
        axes[2].grid(True, alpha=0.3)

        fig.suptitle("Power vs Displacement")
        fig.tight_layout()
        fig.savefig(os.path.join(run_dir, "power_vs_displacement.png"), dpi=150)

        results_path = os.path.join(run_dir, "results.txt")
        with open(results_path, "w", encoding="utf-8") as f:
            f.write(f"start_power={start_power:.3f} dBm\n")
            f.write(f"end_power={end_power:.3f} dBm\n")
            f.write(f"delta_power={delta_power:.3f} dB\n")
            f.write(f"x_pos={x_pos}\n")
            f.write(f"x_best_power={x_best:.3f} dBm\n")
            f.write(f"y_pos={y_pos}\n")
            f.write(f"y_best_power={y_best:.3f} dBm\n")
            f.write(f"r_pos={r_pos}\n")
            f.write(f"r_best_power={r_best:.3f} dBm\n")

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
