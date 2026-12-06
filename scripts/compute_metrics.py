"""
Tum simulasyon sonuclarini ham dalga sekillerinden (LTspice .raw) TEK bir guc
tanimiyla yeniden hesaplar ve report/metrics.json dosyasina yazar.

Guc tanimi (tum tablolar/sekiller icin ortak):
    Pin,tot = P_src + P_drv
    P_src   : 20 V kaynaktan cekilen ortalama guc (kaynak ic direnci dahil)
    P_drv   : gate surucu beslemesinden cekilen ortalama guc
    eta     = Po / Pin,tot
    P_kayip = Pin,tot - Po  (bilesenlerin toplami + kucuk sayisal fark)
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

from raw_parser import parse_raw, parse_log

ROOT = Path(__file__).resolve().parent.parent
SIM = ROOT / "sim"
OUT = ROOT / "report" / "metrics.json"

T0, T1 = 4.0e-3, 4.5e-3          # kararli durum olcum araligi
VDRV = 10.0
FS = 200e3
L_VAL, CO_VAL = 12e-6, 100e-6
R_DCR, R_ESR_O, R_ESR_IN, R_SRC = 0.025, 0.015, 0.020, 0.010
VTH = 1.7


def tavg(y: np.ndarray, t: np.ndarray) -> float:
    return float(np.trapezoid(y, t) / (t[-1] - t[0]))


def trms(y: np.ndarray, t: np.ndarray) -> float:
    return float(np.sqrt(np.trapezoid(y * y, t) / (t[-1] - t[0])))


def window(d: Dict[str, np.ndarray], t0: float = T0, t1: float = T1) -> Dict[str, np.ndarray]:
    m = (d["time"] >= t0) & (d["time"] <= t1)
    return {k: v[m] for k, v in d.items()}


def steady_state(d: Dict[str, np.ndarray], sync: bool = True) -> Dict:
    w = window(d)
    t = w["time"]
    vo, il = w["v(vo)"], w["i(v_isense)"]
    vsw, vin = w["v(sw)"], w["v(vin)"]

    p_src = tavg(-w["v(in_src)"] * w["i(v_in)"], t)
    po = tavg(vo * w["i(ro)"], t)
    igh = w["ig(m_qh)"]
    p_drv = VDRV * tavg(np.maximum(igh, 0.0), t)
    if sync:
        igl = w["ig(m_ql)"]
        p_drv += VDRV * tavg(np.maximum(igl, 0.0), t)
    pin_tot = p_src + p_drv

    loss = {
        "QH": tavg((vin - vsw) * w["id(m_qh)"], t),
        "LOW": tavg(vsw * w["id(m_ql)"], t) if sync else tavg(-vsw * w["i(d_l)"], t),
        "GATE": p_drv,
        "L": tavg(il * il * R_DCR, t),
        "CAP": tavg(w["i(c_o)"] ** 2 * R_ESR_O, t) + tavg(w["i(c_in)"] ** 2 * R_ESR_IN, t),
        "RSRC": tavg(w["i(r_src)"] ** 2 * R_SRC, t),
    }
    total = pin_tot - po
    loss["OTHER"] = total - sum(loss.values())

    res = {
        "Vo_avg": tavg(vo, t),
        "Vo_pp": float(vo.max() - vo.min()),
        "IL_avg": tavg(il, t),
        "IL_pk": float(il.max()),
        "IL_min": float(il.min()),
        "IL_pp": float(il.max() - il.min()),
        "IL_rms": trms(il, t),
        "Io": tavg(w["i(ro)"], t),
        "P_src": p_src,
        "P_drv": p_drv,
        "Pin_tot": pin_tot,
        "Po": po,
        "P_loss": total,
        "Eff": 100.0 * po / pin_tot,
        "loss": loss,
        "Vsw_min": float(vsw.min()),
        "Vsw_max": float(vsw.max()),
        "VDS_QH_max": float((vin - vsw).max()),
        "ID_QH_pk": float(w["id(m_qh)"].max()),
        "ICin_rms": trms(w["i(c_in)"], t),
        "ICo_rms": trms(w["i(c_o)"], t),
    }
    if sync:
        vgsh = w["v(gh)"] - vsw
        vgsl = w["v(gl)"]
        both_on = (vgsh > VTH) & (vgsl > VTH)
        shoot = np.where(both_on, np.minimum(np.maximum(w["id(m_qh)"], 0), np.maximum(w["id(m_ql)"], 0)), 0.0)
        res["Vgs_overlap"] = float(np.minimum(vgsh, vgsl).max())
        res["I_shoot_pk"] = float(shoot.max())
        # Govde diyodu iletim suresi (vSW < -0.3 V), cevrim basina ns
        dt = np.diff(t)
        neg = (vsw[:-1] < -0.3)
        n_cyc = (t[-1] - t[0]) * FS
        res["t_body_ns"] = float(np.sum(dt[neg]) / n_cyc * 1e9)
        res["VDS_QL_max"] = float(vsw.max())
        res["ID_QL_rms"] = trms(w["id(m_ql)"], t)
    return res


def step_params(log_path: Path) -> List[Dict[str, float]]:
    out = []
    for ln in parse_log(log_path)["steps"]:
        params = {}
        for k, v in re.findall(r"(\w+)=([0-9.eE+-]+)", ln):
            params[k.lower()] = float(v)
        out.append(params)
    return out


def analytic(vin: float) -> Dict:
    vo, io = 5.0, 5.0
    d = vo / vin
    dil = (vin - vo) * d / (FS * L_VAL)
    dvo_c = dil / (8 * FS * CO_VAL)
    dvo_esr = dil * R_ESR_O
    i2 = io ** 2 + dil ** 2 / 12
    return {
        "Vin": vin,
        "D": d,
        "dIL": dil,
        "IL_pk": io + dil / 2,
        "IL_min_5A": io - dil / 2,
        "IL_min_1A": 1.0 - dil / 2,
        "dVo_C_mV": dvo_c * 1e3,
        "dVo_ESR_mV": dvo_esr * 1e3,
        "I_QH_rms": float(np.sqrt(d * i2)),
        "I_QL_rms": float(np.sqrt((1 - d) * i2)),
        "I_Cin_rms": io * float(np.sqrt(d * (1 - d))),
    }


def main() -> None:
    m: Dict = {}

    # ---- Asama 1 (ideal) ----
    d1 = parse_raw(SIM / "stage1_ideal_openloop.raw")[0][0]
    w = window(d1, 3.5e-3, 4.0e-3)
    m["stage1"] = {
        "Vo_avg": tavg(w["v(vo)"], w["time"]),
        "Vo_pp": float(w["v(vo)"].max() - w["v(vo)"].min()),
        "IL_pk": float(w["i(l1)"].max()),
        "IL_min": float(w["i(l1)"].min()),
        "IL_pp": float(w["i(l1)"].max() - w["i(l1)"].min()),
    }

    # ---- Nominal kapali cevrim (20 V, 5 A, 50 ns) ----
    d2 = parse_raw(SIM / "stage2_closedloop_nom.raw")[0][0]
    nom = steady_state(d2, sync=True)
    t, vo, il = d2["time"], d2["v(vo)"], d2["i(v_isense)"]
    st = t <= 3.0e-3
    i90 = np.argmax(vo >= 4.5)
    inside = (np.abs(vo - 5.0) <= 0.1)
    # banda girip bir daha cikmadigi ilk an
    last_out = np.where(~inside & (t <= 4.5e-3))[0]
    t_settle = float(t[last_out[-1] + 1]) if len(last_out) else 0.0
    nom["startup"] = {
        "Vo_max": float(vo[st].max()),
        "overshoot_mV": float((vo[st].max() - 5.0) * 1e3),
        "IL_pk": float(il[st].max()),
        "t_rise90_ms": float(t[i90] * 1e3),
        "t_settle_ms": t_settle * 1e3,
    }
    m["nominal"] = nom

    # ---- Test 1: Vin x yuk matrisi ----
    steps = parse_raw(SIM / "test1_vin_sweep.raw")[0]
    params = step_params(SIM / "test1_vin_sweep.log")
    mat = []
    for d, p in zip(steps, params):
        r = steady_state(d, sync=True)
        r["Vin"] = p["vin_val"]
        r["Ro"] = p["ro_val"]
        r["Io_nom"] = 5.0 / p["ro_val"]
        mat.append(r)
    m["matrix"] = mat

    # ---- Test 2: yuk basamagi ----
    d = parse_raw(SIM / "test2_load_step.raw")[0][0]
    t, vo, il = d["time"], d["v(vo)"], d["i(v_isense)"]

    def rec(t_step, t_end, band):
        msk = (t >= t_step) & (t <= t_end)
        ts, vs = t[msk], vo[msk]
        out = np.where(np.abs(vs - 5.0) > band)[0]
        if len(out) == 0:
            return 0.0
        return float((ts[min(out[-1] + 1, len(ts) - 1)] - t_step) * 1e6)

    def wavg(a, b):
        msk = (t >= a) & (t <= b)
        return tavg(vo[msk], t[msk])

    v1 = wavg(3.0e-3, 3.45e-3)
    v5 = wavg(4.5e-3, 4.95e-3)
    up = (t >= 3.5e-3) & (t <= 4.95e-3)
    dn = (t >= 5.0e-3) & (t <= 6.45e-3)
    m["load_step"] = {
        "Vo_1A": v1, "Vo_5A": v5,
        "Vo_min": float(vo[up].min()), "droop_mV": float((v1 - vo[up].min()) * 1e3),
        "Vo_max": float(vo[dn].max()), "over_mV": float((vo[dn].max() - v5) * 1e3),
        "IL_pk": float(il[up].max()),
        "t_rec_up_1": rec(3.5e-3, 4.95e-3, 0.05), "t_rec_up_2": rec(3.5e-3, 4.95e-3, 0.10),
        "t_rec_dn_1": rec(5.0e-3, 6.45e-3, 0.05), "t_rec_dn_2": rec(5.0e-3, 6.45e-3, 0.10),
    }

    # ---- Test 3: Schottky (asenkron) ----
    d3 = parse_raw(SIM / "test3_schottky_async.raw")[0][0]
    m["schottky"] = steady_state(d3, sync=False)

    # ---- Test 4: olu zaman taramasi ----
    steps = parse_raw(SIM / "test4_deadtime_sweep.raw")[0]
    params = step_params(SIM / "test4_deadtime_sweep.log")
    dt_rows = []
    for d, p in zip(steps, params):
        r = steady_state(d, sync=True)
        r["t_dead_ns"] = round(p["t_dead_val"] * 1e9)
        dt_rows.append(r)
    m["deadtime"] = dt_rows

    # ---- Analitik boyutlandirma ----
    m["analytic"] = [analytic(v) for v in (18.0, 20.0, 22.0)]

    OUT.write_text(json.dumps(m, indent=2, ensure_ascii=False), encoding="utf-8")

    # ---- Konsol ozeti / tutarlilik kontrolu ----
    def show(tag, r):
        L = r["loss"]
        print(f"{tag:22s} Vo={r['Vo_avg']:.4f} Vpp={r['Vo_pp']*1e3:6.2f}mV ILpk={r['IL_pk']:.3f} "
              f"Psrc={r['P_src']:.4f} Pdrv={r['P_drv']:.4f} Po={r['Po']:.4f} Ploss={r['P_loss']:.4f} "
              f"Eff={r['Eff']:.3f}% other={L['OTHER']*1e3:+.1f}mW")
    show("NOMINAL 20V 5A", nom)
    for r in mat:
        show(f"MAT {r['Vin']:.0f}V Ro={r['Ro']:.0f}", r)
    show("SCHOTTKY", m["schottky"])
    for r in dt_rows:
        show(f"DT {r['t_dead_ns']}ns", r)
        print(f"{'':22s} tbody={r['t_body_ns']:.1f}ns overlap={r['Vgs_overlap']:.3f} shoot={r['I_shoot_pk']:.3f}")
    print("startup:", nom["startup"])
    print("load_step:", m["load_step"])
    print(f"[DONE] {OUT}")


if __name__ == "__main__":
    main()
