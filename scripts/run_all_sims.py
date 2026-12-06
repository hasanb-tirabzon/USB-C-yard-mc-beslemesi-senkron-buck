"""
Runs all LTspice simulations in batch mode (-b), parses .log/.raw outputs,
computes loss breakdown & target compliance, and saves report/simulation_summary.json.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Dict, Any, List
import numpy as np

from raw_parser import parse_raw, parse_log

ROOT = Path(__file__).resolve().parent.parent
SIM_DIR = ROOT / "sim"
REPORT_DIR = ROOT / "report"
LTSPICE_EXE = Path(r"C:\Program Files\LTspice\LTspice.exe")

SIM_FILES = [
    "stage1_ideal_openloop.cir",
    "stage2_closedloop_nom.cir",
    "test1_vin_sweep.cir",
    "test2_load_step.cir",
    "test3_schottky_async.cir",
    "test4_deadtime_sweep.cir",
    "sync_buck_main.asc",
]


def run_ltspice(target: Path) -> int:
    proc = subprocess.run(
        [str(LTSPICE_EXE), "-b", str(target)],
        cwd=str(SIM_DIR),
        capture_output=True,
        text=True,
    )
    return proc.returncode


def compute_recovery_time(
    t: np.ndarray,
    v: np.ndarray,
    t_step: float,
    t_end: float,
    v_target: float = 5.0,
    band: float = 0.05,
) -> float:
    """
    Time from t_step until |v(t) - v_target| remains <= band until t_end.
    Returns recovery time in seconds (0.0 if never left band).
    """
    mask = (t >= t_step) & (t <= t_end)
    ts = t[mask]
    vs = v[mask]
    outside = np.where(np.abs(vs - v_target) > band)[0]
    if len(outside) == 0:
        return 0.0
    last_out_idx = int(outside[-1])
    if last_out_idx >= len(ts) - 1:
        return float(t_end - t_step)
    return float(ts[last_out_idx + 1] - t_step)


def main() -> None:
    parse_only = "--parse-only" in sys.argv
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    summary: Dict[str, Any] = {"runs": {}}

    for fname in SIM_FILES:
        fpath = SIM_DIR / fname
        if not fpath.exists():
            print(f"[SKIP] Missing: {fpath}")
            continue
        log_path = fpath.with_suffix(".log")
        if not parse_only:
            print(f"[RUN ] {fname} ...")
            rc = run_ltspice(fpath)
            if rc != 0 or not log_path.exists():
                print(f"[FAIL] {fname}: rc={rc}")
                sys.exit(1)
        else:
            rc = 0
            if not log_path.exists():
                print(f"[FAIL] Missing log: {log_path}")
                sys.exit(1)

        log_data = parse_log(log_path)
        if log_data["errors"]:
            print(f"[ERR ] {fname} log errors: {log_data['errors']}")
            sys.exit(1)

        summary["runs"][fname] = {
            "returncode": rc,
            "single_meas": log_data["single_meas"],
            "step_meas": log_data["step_meas"],
            "steps": log_data["steps"],
        }
        print(f"[OK  ] {fname}: {len(log_data['single_meas'])} single, {len(log_data['step_meas'])} stepped meas")

    # Enrich Test 2 (Load Step) with exact Python recovery time & droop metrics
    t2_raw = SIM_DIR / "test2_load_step.raw"
    if t2_raw.exists():
        steps, _ = parse_raw(t2_raw)
        d = steps[0]
        t = d["time"]
        vo = d["v(vo)"]
        il = d["i(v_isense)"]

        m_1a = (t >= 3.0e-3) & (t <= 3.45e-3)
        m_up = (t >= 3.5e-3) & (t <= 4.95e-3)
        m_5a = (t >= 4.5e-3) & (t <= 4.95e-3)
        m_dn = (t >= 5.0e-3) & (t <= 6.45e-3)

        vo_1a = float(np.mean(vo[m_1a]))
        vo_5a = float(np.mean(vo[m_5a]))
        vo_min_up = float(np.min(vo[m_up]))
        vo_max_dn = float(np.max(vo[m_dn]))

        t_rec_up_1pct = compute_recovery_time(t, vo, 3.5e-3, 4.95e-3, v_target=5.0, band=0.05)
        t_rec_up_2pct = compute_recovery_time(t, vo, 3.5e-3, 4.95e-3, v_target=5.0, band=0.10)
        t_rec_dn_1pct = compute_recovery_time(t, vo, 5.0e-3, 6.45e-3, v_target=5.0, band=0.05)
        t_rec_dn_2pct = compute_recovery_time(t, vo, 5.0e-3, 6.45e-3, v_target=5.0, band=0.10)

        summary["load_step_exact"] = {
            "vo_1a_avg": vo_1a,
            "vo_5a_avg": vo_5a,
            "vo_min_droop": vo_min_up,
            "dv_droop_V": vo_1a - vo_min_up,
            "dv_droop_mV": (vo_1a - vo_min_up) * 1000.0,
            "il_pk_stepup": float(np.max(il[m_up])),
            "vo_max_over": vo_max_dn,
            "dv_over_V": vo_max_dn - vo_5a,
            "dv_over_mV": (vo_max_dn - vo_5a) * 1000.0,
            "t_rec_up_1pct_us": t_rec_up_1pct * 1e6,
            "t_rec_up_2pct_us": t_rec_up_2pct * 1e6,
            "t_rec_dn_1pct_us": t_rec_dn_1pct * 1e6,
            "t_rec_dn_2pct_us": t_rec_dn_2pct * 1e6,
        }

    # Enrich Test 4 (Dead-time) with dead-time list & switching edge info
    t4_log = summary["runs"].get("test4_deadtime_sweep.cir", {})
    if t4_log:
        dead_times_ns = [20, 50, 100, 200]
        summary["deadtime_table"] = []
        smeas = t4_log["step_meas"]
        for idx, dt_ns in enumerate(dead_times_ns):
            row = {"t_dead_ns": dt_ns}
            for k in ("Vo_avg", "Vo_pp", "Pin", "Po", "P_drv", "P_QH", "P_QL", "Eff_pwr", "Eff_tot", "Vsw_min", "Vsw_max", "Vgs_overlap", "I_shoot_pk"):
                kl = k.lower()
                # Match case-insensitively
                matched = next((mk for mk in smeas if mk.lower() == kl), None)
                if matched and idx < len(smeas[matched]):
                    row[k] = smeas[matched][idx]["value"]
            summary["deadtime_table"].append(row)

    # Enrich Test 1 (Vin sweep) table
    t1_log = summary["runs"].get("test1_vin_sweep.cir", {})
    if t1_log:
        vins = [18, 20, 22]
        summary["vin_table"] = []
        smeas = t1_log["step_meas"]
        for idx, vin in enumerate(vins):
            row = {"Vin_V": vin}
            for k in ("Vo_avg", "Vo_pp", "IL_avg", "IL_pk", "IL_pp", "Pin", "Po", "P_drv", "Eff_pwr", "Eff_tot"):
                matched = next((mk for mk in smeas if mk.lower() == k.lower()), None)
                if matched and idx < len(smeas[matched]):
                    row[k] = smeas[matched][idx]["value"]
            summary["vin_table"].append(row)

    out_json = REPORT_DIR / "simulation_summary.json"
    out_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n[DONE] Saved {out_json}")


if __name__ == "__main__":
    main()
