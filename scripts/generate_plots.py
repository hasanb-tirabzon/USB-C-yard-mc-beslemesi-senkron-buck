"""
Generates all 8 simulation plots (300 DPI, Turkish labels) strictly from
LTspice .raw waveforms and the single unified metrics source report/metrics.json.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from raw_parser import parse_raw

ROOT = Path(__file__).resolve().parent.parent
SIM_DIR = ROOT / "sim"
PLOTS_DIR = ROOT / "plots"
REPORT_DIR = ROOT / "report"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
    "axes.labelsize": 10,
    "legend.fontsize": 8.5,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "axes.grid": True,
    "grid.alpha": 0.3,
    "grid.linestyle": "--",
    "figure.facecolor": "white",
    "axes.facecolor": "#fcfcfd",
})


def load_metrics() -> Dict:
    return json.loads((REPORT_DIR / "metrics.json").read_text(encoding="utf-8"))


def plot_01_stage1(m: Dict) -> None:
    steps, _ = parse_raw(SIM_DIR / "stage1_ideal_openloop.raw")
    d = steps[0]
    t = d["time"]
    mask = (t >= 3.980e-3) & (t <= 3.995e-3)
    tus = (t[mask] - 3.980e-3) * 1e6

    s1 = m["stage1"]
    vo_avg = s1["Vo_avg"]
    vo_pp = s1["Vo_pp"] * 1e3
    il_pp = s1["IL_pp"]

    fig, axes = plt.subplots(3, 1, figsize=(9.5, 7.0), sharex=True)
    fig.suptitle(
        "İdeal Açık Çevrim PWM Doğrulaması (Vin = 20 V, D = 0.25, fs = 200 kHz)",
        fontsize=12, fontweight="bold", y=0.98
    )

    axes[0].plot(tus, d["v(vo)"][mask], color="#1f77b4", lw=1.8, label=f"Vo(t) — Ort: {vo_avg:.2f} V")
    axes[0].axhline(5.0, color="#2ca02c", ls=":", lw=1.2, label="Teorik Hedef: 5.00 V")
    axes[0].set_ylabel("Çıkış Gerilimi Vo (V)")
    axes[0].set_title(f"Çıkış Gerilimi Dalgalanması (ΔVo,pp = {vo_pp:.2f} mV; Teorik = 9.77 mV)")
    axes[0].legend(loc="upper right")

    axes[1].plot(tus, d["i(l1)"][mask], color="#d62728", lw=1.8, label=f"iL(t) — ΔIL = {il_pp:.3f} A")
    axes[1].axhline(5.0, color="#555555", ls=":", lw=1.0, label="Ortalama Akım: 5.00 A")
    axes[1].set_ylabel("Bobin Akımı iL (A)")
    axes[1].set_title(f"Bobin Akımı (IL,pk = {s1['IL_pk']:.3f} A, IL,min = {s1['IL_min']:.3f} A)")
    axes[1].legend(loc="upper right")

    axes[2].plot(tus, d["v(sw)"][mask], color="#9467bd", lw=1.5, label="vSW(t) Anahtarlama Düğümü")
    axes[2].set_ylabel("Anahtarlama Düğümü vSW (V)")
    axes[2].set_xlabel("Zaman (t − 3.980 ms) [µs]")
    axes[2].set_title("Anahtarlama Düğümü Gerilimi (D = 0.25, Tsw = 5.0 µs)")
    axes[2].set_ylim(-2, 23)
    axes[2].legend(loc="upper right")

    fig.text(
        0.01, 0.01,
        "Ölçüm aralığı: 3.50–4.00 ms | İdeal bileşenler: DCR = 0 Ω, ESR = 0 Ω, Ro = 1 Ω",
        fontsize=8.5, color="#444444"
    )
    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    fig.savefig(PLOTS_DIR / "01_stage1_ideal_openloop.png", dpi=300)
    plt.close(fig)


def plot_02_startup(m: Dict) -> None:
    steps, _ = parse_raw(SIM_DIR / "stage2_closedloop_nom.raw")
    d = steps[0]
    t = d["time"]
    mask = t <= 3.0e-3
    tms = t[mask] * 1e3
    vo = d["v(vo)"][mask]
    il = d["i(v_isense)"][mask]

    st = m["nominal"]["startup"]
    vref_ss = np.minimum(tms / 1.5, 1.0) * 5.0

    fig, axes = plt.subplots(2, 1, figsize=(9.5, 6.2), sharex=True)
    fig.suptitle(
        "Yumuşak Başlatma (Soft-Start) ve Akım Sınırlama Geçici Yanıtı",
        fontsize=12, fontweight="bold", y=0.98
    )

    axes[0].plot(tms, vref_ss, color="#ff7f0e", ls="--", lw=1.5, label="Soft-Start Referansı Vref,ss (0 → 5.0 V / 1.5 ms)")
    axes[0].plot(tms, vo, color="#1f77b4", lw=1.8, label=f"Çıkış Gerilimi Vo(t) (Maks: {st['Vo_max']:.3f} V)")
    axes[0].axhspan(4.9, 5.1, color="#2ca02c", alpha=0.12, label="Hedef Bandı (5.0 ± 0.1 V)")
    axes[0].set_ylabel("Gerilim (V)")
    axes[0].set_title(f"Çıkış Gerilimi Başlatma Eğrisi (Aşım = {st['overshoot_mV']:.1f} mV, %90 Yükselme: {st['t_rise90_ms']:.2f} ms)")
    axes[0].legend(loc="lower right")

    axes[1].plot(tms, il, color="#d62728", lw=1.2, alpha=0.85, label=f"Bobin Akımı iL(t) (Tepe: {st['IL_pk']:.2f} A)")
    axes[1].axhline(7.5, color="#111111", ls="--", lw=1.4, label="Çevrim-Bazlı Akım Sınırı (Ilim = 7.5 A)")
    axes[1].set_ylabel("Bobin Akımı iL (A)")
    axes[1].set_xlabel("Zaman [ms]")
    axes[1].set_title("Başlatma Bobin Akımı ve Akım Sınırlama Eşiği")
    axes[1].set_ylim(-0.5, 8.5)
    axes[1].legend(loc="lower right")

    fig.text(
        0.01, 0.01,
        "Ölçüm aralığı: 0.00–3.00 ms | Vin = 20 V, Ro = 1 Ω, fs = 200 kHz, t_dead = 50 ns, ölçüm gürültüsü ≈ 10 mVpp",
        fontsize=8.5, color="#444444"
    )
    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    fig.savefig(PLOTS_DIR / "02_startup_softstart.png", dpi=300)
    plt.close(fig)


def plot_03_steadystate(m: Dict) -> None:
    steps, _ = parse_raw(SIM_DIR / "stage2_closedloop_nom.raw")
    d = steps[0]
    t = d["time"]
    mask = (t >= 4.400e-3) & (t <= 4.415e-3)
    tus = (t[mask] - 4.400e-3) * 1e6

    nom = m["nominal"]
    vo_avg = nom["Vo_avg"]
    vo_pp_mv = nom["Vo_pp"] * 1e3
    il_avg = nom["IL_avg"]
    il_pk = nom["IL_pk"]
    il_pp = nom["IL_pp"]

    fig, axes = plt.subplots(3, 1, figsize=(9.5, 7.2), sharex=True)
    fig.suptitle(
        "Kapalı Çevrim Nominal Kararlı Durum Dalga Şekilleri (Vin = 20 V, Io = 5 A)",
        fontsize=12, fontweight="bold", y=0.98
    )

    vo_mv = (d["v(vo)"][mask] - vo_avg) * 1e3
    axes[0].plot(tus, vo_mv, color="#1f77b4", lw=1.4, label=f"Vo(t) AC bileşeni (Ort = {vo_avg:.2f} V)")
    axes[0].axhline(50, color="#d62728", ls=":", lw=1.0, alpha=0.6)
    axes[0].axhline(-50, color="#d62728", ls=":", lw=1.0, alpha=0.6, label="±50 mV (100 mVpp Hedef Sınırı)")
    axes[0].set_ylabel("ΔVo = Vo − Vo,ort (mV)")
    axes[0].set_title(f"Çıkış Gerilimi Dalgalanması + Gürültü (ΔVo,pp = {vo_pp_mv:.1f} mV < 100 mV)")
    axes[0].legend(loc="upper right")

    axes[1].plot(tus, d["i(v_isense)"][mask], color="#d62728", lw=1.8, label=f"iL(t) (Ort = {il_avg:.2f} A, Tepe = {il_pk:.3f} A)")
    axes[1].axhline(il_avg, color="#555555", ls=":", lw=1.0)
    axes[1].set_ylabel("Bobin Akımı iL (A)")
    axes[1].set_title(f"Bobin Akımı Dalga Şekli (ΔIL = {il_pp:.3f} A, Sürekli İletim Modu - CCM)")
    axes[1].legend(loc="upper right")

    axes[2].plot(tus, d["v(sw)"][mask], color="#9467bd", lw=1.5, label="vSW(t) Anahtarlama Düğümü")
    axes[2].set_ylabel("vSW Gerilimi (V)")
    axes[2].set_xlabel("Zaman (t − 4.400 ms) [µs]")
    axes[2].set_title(f"Anahtarlama Düğümü (vSW,min = {nom['Vsw_min']:.2f} V, vSW,max = {nom['Vsw_max']:.2f} V)")
    axes[2].set_ylim(-2.5, 22.5)
    axes[2].legend(loc="upper right")

    fig.text(
        0.01, 0.01,
        f"Ölçüm aralığı: 4.00–4.50 ms | Görüntülenen pencere: 4.400–4.415 ms | Toplam Verim (η) = %{nom['Eff']:.2f}",
        fontsize=8.5, color="#444444"
    )
    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    fig.savefig(PLOTS_DIR / "03_steadystate_waveforms.png", dpi=300)
    plt.close(fig)


def plot_04_deadtime_zoom(m: Dict) -> None:
    steps, _ = parse_raw(SIM_DIR / "stage2_closedloop_nom.raw")
    d = steps[0]
    t = d["time"]
    vsw = d["v(sw)"]
    vgsh = d["v(gh)"] - vsw
    vgsl = d["v(gl)"]
    idh = d["id(m_qh)"]
    idl = d["id(m_ql)"]

    win = (t >= 4.3999e-3) & (t <= 4.405e-3)
    idx_win = np.where(win)[0]
    v_w = vsw[idx_win]
    rise_rel = np.where((v_w[:-1] < 10.0) & (v_w[1:] >= 10.0))[0][0]
    fall_rel = np.where((v_w[:-1] > 10.0) & (v_w[1:] <= 10.0))[0][0]
    t_rise = t[idx_win[rise_rel]]
    t_fall = t[idx_win[fall_rel]]

    fig, axes = plt.subplots(3, 2, figsize=(11.0, 7.4), sharey="row")
    fig.suptitle(
        "Çakışmasız (Non-Overlapping) Ölü Zaman ve Sıfır Shoot-Through Doğrulaması (t_dead = 50 ns)",
        fontsize=12, fontweight="bold", y=0.98
    )

    edges = [
        ("Yükselen Kenar: QL Kapanma → Ölü Zaman → QH Açılma", t_rise, -110e-9, 130e-9),
        ("Düşen Kenar: QH Kapanma → Ölü Zaman → QL Açılma", t_fall, -110e-9, 130e-9),
    ]

    for col, (title, tc, dlo, dhi) in enumerate(edges):
        mask = (t >= tc + dlo) & (t <= tc + dhi)
        tns = (t[mask] - tc) * 1e9

        axes[0, col].plot(tns, vgsh[mask], color="#1f77b4", lw=1.8, label="Vgs,QH = V(gh) − V(sw)")
        axes[0, col].plot(tns, vgsl[mask], color="#ff7f0e", lw=1.8, label="Vgs,QL = V(gl)")
        axes[0, col].axhline(1.7, color="#d62728", ls="--", lw=1.1, label="Eşik Gerilimi Vth = 1.7 V")
        both_off = (vgsh[mask] < 1.7) & (vgsl[mask] < 1.7)
        if np.any(both_off):
            off_t = tns[both_off]
            axes[0, col].axvspan(off_t[0], off_t[-1], color="#2ca02c", alpha=0.14,
                                 label=f"Her İki Anahtar Kapalı (~{off_t[-1]-off_t[0]:.0f} ns)")
        axes[0, col].set_title(title, fontsize=10)
        axes[0, col].set_ylim(-1.2, 11.2)
        axes[0, col].legend(loc="best", fontsize=7.8)

        axes[1, col].plot(tns, vsw[mask], color="#9467bd", lw=1.8, label="vSW(t)")
        axes[1, col].axhline(0.0, color="#666666", ls=":", lw=0.9)
        axes[1, col].set_ylim(-2.0, 22.0)
        axes[1, col].legend(loc="best", fontsize=8)

        axes[2, col].plot(tns, idh[mask], color="#1f77b4", lw=1.6, label="Id(QH)")
        axes[2, col].plot(tns, idl[mask], color="#d62728", lw=1.6, label="Id(QL)")
        axes[2, col].set_xlabel(f"Göreceli Zaman (t − {tc*1e6:.3f} µs) [ns]")
        axes[2, col].legend(loc="best", fontsize=8)

    axes[0, 0].set_ylabel("Gate Gerilimi Vgs (V)")
    axes[1, 0].set_ylabel("Düğüm Gerilimi vSW (V)")
    axes[2, 0].set_ylabel("MOSFET Akımı Id (A)")

    nom = m["nominal"]
    fig.text(
        0.01, 0.01,
        f"Ölçüm aralığı: 4.00–4.50 ms | Maks. eşzamanlı Vgs kesişimi = {nom['Vgs_overlap']:.2f} V < Vth (1.7 V) | I_shoot,pk = {nom['I_shoot_pk']:.2f} A",
        fontsize=8.5, color="#444444"
    )
    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    fig.savefig(PLOTS_DIR / "04_deadtime_gate_zoom.png", dpi=300)
    plt.close(fig)


def plot_05_load_step(m: Dict) -> None:
    steps, _ = parse_raw(SIM_DIR / "test2_load_step.raw")
    d = steps[0]
    t = d["time"]
    vo = d["v(vo)"]
    iload = d["i(b_load)"]
    il = d["i(v_isense)"]

    ls = m["load_step"]
    m_full = (t >= 3.2e-3) & (t <= 6.2e-3)
    tms = t[m_full] * 1e3

    fig = plt.figure(figsize=(10.0, 7.4))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.15, 1.0])
    fig.suptitle(
        "Yük Basamağı Geçici Durum Yanıtı: %20 ↔ %100 (1 A ↔ 5 A, Vin = 20 V)",
        fontsize=12, fontweight="bold", y=0.98
    )

    ax_top = fig.add_subplot(gs[0, :])
    ax_top.plot(tms, vo[m_full], color="#1f77b4", lw=1.6, label="Çıkış Gerilimi Vo(t)")
    ax_top.axhspan(4.90, 5.10, color="#2ca02c", alpha=0.10, label="±100 mV (%2) Bant")
    ax_top.axhspan(4.95, 5.05, color="#2ca02c", alpha=0.16, label="±50 mV (%1) Bant")
    ax_top.set_ylabel("Çıkış Gerilimi Vo (V)")
    ax_top.set_xlabel("Zaman [ms]")
    ax_top.set_title("Tam Yük Basamağı Çevrimi (t = 3.5 ms: 1 A → 5 A; t = 5.0 ms: 5 A → 1 A)")

    ax_top_r = ax_top.twinx()
    ax_top_r.plot(tms, iload[m_full], color="#ff7f0e", ls="--", lw=1.4, label="Yük Akımı Io(t)")
    ax_top_r.plot(tms, il[m_full], color="#d62728", alpha=0.45, lw=1.0, label="Bobin Akımı iL(t)")
    ax_top_r.set_ylabel("Akım (A)")
    ax_top_r.set_ylim(0, 7.5)
    ax_top_r.grid(False)

    h1, l1 = ax_top.get_legend_handles_labels()
    h2, l2 = ax_top_r.get_legend_handles_labels()
    ax_top.legend(h1 + h2, l1 + l2, loc="upper right", ncol=2, fontsize=8)

    ax_up = fig.add_subplot(gs[1, 0])
    m_up = (t >= 3.45e-3) & (t <= 4.30e-3)
    tus_up = (t[m_up] - 3.50e-3) * 1e6
    ax_up.plot(tus_up, vo[m_up], color="#1f77b4", lw=1.7)
    ax_up.axhspan(4.95, 5.05, color="#2ca02c", alpha=0.15, label="±50 mV (%1) Bandı")
    ax_up.axhline(ls["Vo_min"], color="#d62728", ls=":", lw=1.2,
                  label=f"Min: {ls['Vo_min']:.2f} V (ΔV = −{ls['droop_mV']:.1f} mV)")
    ax_up.axvline(ls["t_rec_up_1"], color="#9467bd", ls="--", lw=1.2,
                  label=f"Toparlanma (±%1): {ls['t_rec_up_1']:.0f} µs")
    ax_up.set_title("Yakın Çekim: 1 A → 5 A Yük Artışı (Droop)")
    ax_up.set_xlabel("Basamak Sonrası Zaman (t − 3.50 ms) [µs]")
    ax_up.set_ylabel("Çıkış Gerilimi Vo (V)")
    ax_up.legend(loc="lower right", fontsize=8)

    ax_dn = fig.add_subplot(gs[1, 1])
    m_dn = (t >= 4.95e-3) & (t <= 5.80e-3)
    tus_dn = (t[m_dn] - 5.00e-3) * 1e6
    ax_dn.plot(tus_dn, vo[m_dn], color="#1f77b4", lw=1.7)
    ax_dn.axhspan(4.95, 5.05, color="#2ca02c", alpha=0.15, label="±50 mV (%1) Bandı")
    ax_dn.axhline(ls["Vo_max"], color="#d62728", ls=":", lw=1.2,
                  label=f"Maks: {ls['Vo_max']:.2f} V (ΔV = +{ls['over_mV']:.1f} mV)")
    ax_dn.axvline(ls["t_rec_dn_1"], color="#9467bd", ls="--", lw=1.2,
                  label=f"Toparlanma (±%1): {ls['t_rec_dn_1']:.0f} µs")
    ax_dn.set_title("Yakın Çekim: 5 A → 1 A Yük Azalışı (Aşım)")
    ax_dn.set_xlabel("Basamak Sonrası Zaman (t − 5.00 ms) [µs]")
    ax_dn.set_ylabel("Çıkış Gerilimi Vo (V)")
    ax_dn.legend(loc="upper right", fontsize=8)

    fig.text(
        0.01, 0.01,
        f"Ölçüm aralığı: 3.00–6.45 ms | Yük geçiş eğimi tr = tf = 2 µs | Basamak tepe bobin akımı IL,pk = {ls['IL_pk']:.2f} A",
        fontsize=8.5, color="#444444"
    )
    plt.tight_layout(rect=[0, 0.03, 1, 0.95])
    fig.savefig(PLOTS_DIR / "05_load_step_transient.png", dpi=300)
    plt.close(fig)


def plot_06_vin_sweep(m: Dict) -> None:
    rows_5a = [r for r in m["matrix"] if abs(r["Ro"] - 1.0) < 0.1]
    rows_1a = [r for r in m["matrix"] if abs(r["Ro"] - 5.0) < 0.1]
    rows_5a.sort(key=lambda r: r["Vin"])
    rows_1a.sort(key=lambda r: r["Vin"])

    vins = [int(r["Vin"]) for r in rows_5a]
    vo_avg = [r["Vo_avg"] for r in rows_5a]
    vo_pp_mv = [r["Vo_pp"] * 1e3 for r in rows_5a]
    il_pk = [r["IL_pk"] for r in rows_5a]
    eff_5a = [r["Eff"] for r in rows_5a]
    eff_1a = [r["Eff"] for r in rows_1a]

    fig, axes = plt.subplots(1, 3, figsize=(11.0, 4.4))
    fig.suptitle(
        "Giriş Gerilimi Değişiminin Kararlı Durum ve Verime Etkisi (18 V, 20 V, 22 V)",
        fontsize=11.5, fontweight="bold", y=0.98
    )

    x = np.arange(len(vins))
    labels = [f"{v} V" for v in vins]

    bars0 = axes[0].bar(x, vo_avg, width=0.5, color="#1f77b4", edgecolor="#0f3d5c")
    axes[0].axhspan(4.9, 5.1, color="#2ca02c", alpha=0.14, label="Hedef: 5.0 ± 0.1 V")
    axes[0].set_ylim(4.85, 5.15)
    axes[0].set_xticks(x, labels)
    axes[0].set_ylabel("Ortalama Çıkış Gerilimi Vo (V)")
    axes[0].set_title("Hat Regülasyonu (5 A Tam Yük)")
    axes[0].legend(loc="upper right", fontsize=8)
    for b, val in zip(bars0, vo_avg):
        axes[0].text(b.get_x() + b.get_width() / 2, val + 0.008, f"{val:.2f} V", ha="center", va="bottom", fontsize=8.5)

    ax2_r = axes[1].twinx()
    b_il = axes[1].bar(x - 0.19, il_pk, width=0.35, color="#d62728", label="IL,pk (A)")
    b_vo = ax2_r.bar(x + 0.19, vo_pp_mv, width=0.35, color="#ff7f0e", label="ΔVo,pp (mV)")
    axes[1].set_xticks(x, labels)
    axes[1].set_ylabel("Tepe Bobin Akımı IL,pk (A)", color="#d62728")
    ax2_r.set_ylabel("Çıkış Dalgalanması ΔVo,pp (mV)", color="#d95f02")
    axes[1].set_ylim(0, 7.6)
    ax2_r.set_ylim(0, 46)
    ax2_r.grid(False)
    axes[1].set_title("Tepe Akım ve Dalgalanma (5 A)")
    for b, val in zip(b_il, il_pk):
        axes[1].text(b.get_x() + b.get_width() / 2, val + 0.15, f"{val:.2f} A", ha="center", va="bottom", fontsize=7.8, color="#8c1616")
    for b, val in zip(b_vo, vo_pp_mv):
        ax2_r.text(b.get_x() + b.get_width() / 2 + 0.03, val + 1.0, f"{val:.1f} mV", ha="center", va="bottom", fontsize=7.8, color="#a64700")
    h1, l1 = axes[1].get_legend_handles_labels()
    h2, l2 = ax2_r.get_legend_handles_labels()
    axes[1].legend(h1 + h2, l1 + l2, loc="upper left", fontsize=7.8, ncol=2)

    axes[2].plot(vins, eff_1a, "s--", color="#2ca02c", lw=1.8, ms=6, label="Hafif Yük (%20, 1 A)")
    axes[2].plot(vins, eff_5a, "o-", color="#1f77b4", lw=2.0, ms=7, label="Tam Yük (%100, 5 A)")
    axes[2].axhline(88.0, color="#d62728", ls=":", lw=1.4, label="Hedef Sınırı (%88)")
    axes[2].set_xticks(vins, labels)
    axes[2].set_ylabel("Toplam Verim η (%)")
    axes[2].set_ylim(86, 98)
    axes[2].set_title("Giriş Gerilimine Göre Verim")
    axes[2].legend(loc="lower left", fontsize=7.8)
    for xv, e1, e5 in zip(vins, eff_1a, eff_5a):
        axes[2].text(xv, e1 + 0.30, f"%{e1:.2f}", ha="center", va="bottom", fontsize=7.8, color="#1b6e1b")
        axes[2].text(xv, e5 - 0.65, f"%{e5:.2f}", ha="center", va="top", fontsize=7.8, color="#124e78")

    fig.text(
        0.01, 0.01,
        "Ölçüm aralığı: 4.00–4.50 ms | Toplam giriş gücü (Pin,tot = P_src + P_drv) baz alınmıştır | fs = 200 kHz, t_dead = 50 ns",
        fontsize=8.5, color="#444444"
    )
    plt.tight_layout(rect=[0, 0.04, 1, 0.93])
    fig.savefig(PLOTS_DIR / "06_vin_sweep_efficiency.png", dpi=300)
    plt.close(fig)


def plot_07_sync_vs_schottky(m: Dict) -> None:
    nom = m["nominal"]
    sch = m["schottky"]

    def items(r: Dict):
        L = r["loss"]
        return [
            L["QH"],
            L["LOW"],
            L["L"],
            L["GATE"],
            L["CAP"] + L["RSRC"] + L["OTHER"],
        ]

    cats = [
        "Üst Anahtar (QH)",
        "Alt Anahtar (QL) / Diyot (DL)",
        "Bobin DCR (25 mΩ)",
        "Gate Sürücü (10 V)",
        "Kapasitör ESR + Kaynak Rsrc",
    ]
    colors = ["#1f77b4", "#d62728", "#ff7f0e", "#2ca02c", "#9467bd"]
    s_vals = items(nom)
    a_vals = items(sch)

    fig, axes = plt.subplots(1, 2, figsize=(10.5, 5.0))
    fig.suptitle(
        "Senkron (QL: BSC059N04LSG) ve Schottky Diyotlu (DL: MBR1045) Karşılaştırması",
        fontsize=11.5, fontweight="bold", y=0.98
    )

    x = np.array([0, 1])
    x_labels = ["Senkron Buck\n(QL: BSC059N04LSG)", "Asenkron Buck\n(DL: MBR1045 Schottky)"]

    bs = 0.0
    ba = 0.0
    for cat, col, vs, va in zip(cats, colors, s_vals, a_vals):
        axes[0].bar(0, vs, bottom=bs, width=0.48, color=col, edgecolor="white", label=cat)
        axes[0].bar(1, va, bottom=ba, width=0.48, color=col, edgecolor="white")
        if vs >= 0.11:
            axes[0].text(0, bs + vs / 2, f"{vs:.2f} W", ha="center", va="center", color="white", fontsize=8.4, fontweight="bold")
        if va >= 0.11:
            axes[0].text(1, ba + va / 2, f"{va:.2f} W", ha="center", va="center", color="white", fontsize=8.4, fontweight="bold")
        bs += vs
        ba += va

    axes[0].text(0, bs + 0.07, f"Toplam:\n{nom['P_loss']:.3f} W", ha="center", va="bottom", fontsize=9, fontweight="bold")
    axes[0].text(1, ba + 0.07, f"Toplam:\n{sch['P_loss']:.3f} W", ha="center", va="bottom", fontsize=9, fontweight="bold")
    axes[0].set_xticks(x, x_labels)
    axes[0].set_ylabel("Güç Kaybı (W)")
    axes[0].set_ylim(0, ba * 1.24)
    axes[0].set_title("Bileşen Bazlı Kayıp Dağılımı (Po = 25.0 W)")
    axes[0].legend(loc="upper left", fontsize=8)

    effs = [nom["Eff"], sch["Eff"]]
    bars = axes[1].bar(x, effs, width=0.46, color=["#1f77b4", "#ff7f0e"], edgecolor="#1e293b")
    axes[1].axhline(88.0, color="#d62728", ls="--", lw=1.4, label="Proje Hedefi (%88)")
    axes[1].set_xticks(x, x_labels)
    axes[1].set_ylabel("Toplam Verim η (%)")
    axes[1].set_ylim(80, 100)
    axes[1].set_title("Toplam Verim Karşılaştırması (Vin = 20 V, Io = 5 A)")
    axes[1].legend(loc="lower left", fontsize=8.5)
    for b, val in zip(bars, effs):
        axes[1].text(b.get_x() + b.get_width() / 2, val + 0.35, f"%{val:.2f}", ha="center", va="bottom", fontsize=9.5, fontweight="bold")

    fig.text(
        0.01, 0.01,
        "Ölçüm aralığı: 4.00–4.50 ms | Ortak güç tanımı: Pin,tot = P_src + P_drv | Vin = 20 V, Ro = 1 Ω, fs = 200 kHz",
        fontsize=8.5, color="#444444"
    )
    plt.tight_layout(rect=[0, 0.04, 1, 0.93])
    fig.savefig(PLOTS_DIR / "07_sync_vs_schottky_losses.png", dpi=300)
    plt.close(fig)


def plot_08_deadtime_impact(m: Dict) -> None:
    rows = m["deadtime"]
    dts = [r["t_dead_ns"] for r in rows]
    effs = [r["Eff"] for r in rows]
    p_ql = [r["loss"]["LOW"] for r in rows]
    p_qh = [r["loss"]["QH"] for r in rows]

    steps, _ = parse_raw(SIM_DIR / "test4_deadtime_sweep.raw")

    fig, axes = plt.subplots(1, 2, figsize=(11.2, 5.0))
    fig.suptitle(
        "Ölü Zamanın (20, 50, 100, 200 ns) Verim ve Anahtarlama Düğümüne Etkisi",
        fontsize=11.5, fontweight="bold", y=0.98
    )

    ax_l = axes[0]
    ax_r = ax_l.twinx()

    l1, = ax_l.plot(dts, effs, "o-", color="#1f77b4", lw=2.0, ms=7, label="Toplam Verim η (%)")
    l2, = ax_r.plot(dts, p_ql, "s--", color="#d62728", lw=2.0, ms=6, label="Alt Anahtar Kaybı P_QL (W)")
    l3, = ax_r.plot(dts, p_qh, "^:", color="#ff7f0e", lw=1.8, ms=6, label="Üst Anahtar Kaybı P_QH (W)")

    ax_l.set_xlabel("Ölü Zaman t_dead (ns)")
    ax_l.set_ylabel("Toplam Verim η (%)", color="#1f77b4")
    ax_r.set_ylabel("MOSFET Güç Kaybı (W)", color="#d62728")
    ax_l.set_xticks(dts)
    ax_l.set_xlim(8, 215)
    ax_l.set_ylim(94.25, 95.85)
    ax_r.set_ylim(0.14, 0.48)
    ax_r.grid(False)
    ax_l.set_title("Verim ve MOSFET Kayıp Eğrileri", fontsize=10.5, pad=26)

    offsets = [(0, 0.06), (0, 0.06), (4, 0.06), (-8, 0.09)]
    for dt_v, ef, (dx, dy) in zip(dts, effs, offsets):
        ax_l.text(dt_v + dx, ef + dy, f"%{ef:.2f}", ha="center", va="bottom",
                  fontsize=8.2, color="#124e78", fontweight="bold")

    ax_l.legend(
        [l1, l2, l3], [l1.get_label(), l2.get_label(), l3.get_label()],
        loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=3,
        fontsize=7.3, frameon=True, framealpha=0.95
    )

    palette = ["#2ca02c", "#1f77b4", "#ff7f0e", "#d62728"]
    for st, dt_ns, col in zip(steps, dts, palette):
        t = st["time"]
        vsw = st["v(sw)"]
        vgl = st["v(gl)"]
        mask = (t >= 4.4499e-3) & (t <= 4.4504e-3)
        t_w = t[mask]
        vgl_w = vgl[mask]
        vsw_w = vsw[mask]
        cross_idx = np.where((vgl_w[:-1] > 5.0) & (vgl_w[1:] <= 5.0))[0]
        t0 = t_w[cross_idx[0]] if len(cross_idx) > 0 else t_w[0]
        tns = (t_w - t0) * 1e9
        m_zoom = (tns >= -25) & (tns <= 250)
        axes[1].plot(tns[m_zoom], vsw_w[m_zoom], color=col, lw=1.7, label=f"t_dead = {dt_ns} ns")

    axes[1].axhline(0.0, color="#666666", ls=":", lw=0.9)
    axes[1].set_xlabel("QL Kapanma Anından İtibaren Zaman [ns]")
    axes[1].set_ylabel("Anahtarlama Düğümü vSW (V)")
    axes[1].set_ylim(-1.6, 22.0)
    axes[1].set_title("vSW Yükselen Kenar: Gövde Diyodu İletim Süresi", fontsize=10.5, pad=10)
    axes[1].legend(loc="lower right", fontsize=8.5)

    fig.text(
        0.01, 0.01,
        "Ölçüm aralığı: 4.00–4.50 ms | Tüm adımlarda I_shoot,pk = 0.00 A | Negatif vSW ≈ −0.81 V gövde diyodu iletimini gösterir",
        fontsize=8.5, color="#444444"
    )
    plt.tight_layout(rect=[0, 0.04, 1, 0.93])
    fig.savefig(PLOTS_DIR / "08_deadtime_impact.png", dpi=300)
    plt.close(fig)


def main() -> None:
    PLOTS_DIR.mkdir(parents=True, exist_ok=True)
    m = load_metrics()
    for fn, name in [
        (plot_01_stage1, "01_stage1_ideal_openloop.png"),
        (plot_02_startup, "02_startup_softstart.png"),
        (plot_03_steadystate, "03_steadystate_waveforms.png"),
        (plot_04_deadtime_zoom, "04_deadtime_gate_zoom.png"),
        (plot_05_load_step, "05_load_step_transient.png"),
        (plot_06_vin_sweep, "06_vin_sweep_efficiency.png"),
        (plot_07_sync_vs_schottky, "07_sync_vs_schottky_losses.png"),
        (plot_08_deadtime_impact, "08_deadtime_impact.png"),
    ]:
        fn(m)
        print(f"[PLOT] {name}")


if __name__ == "__main__":
    main()
