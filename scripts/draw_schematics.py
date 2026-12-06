"""
Generates clean, high-resolution (300 DPI) circuit schematics for the student report:
  1) plots/sema_guc_kati.png : Synchronous Buck power stage + external PI/driver block
  2) plots/sema_kontrol.png  : External PI controller, soft-start, current limit, and dead-time gate driver
"""
from __future__ import annotations

from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

ROOT = Path(__file__).resolve().parent.parent
PLOTS = ROOT / "plots"

plt.rcParams["font.family"] = "DejaVu Sans"


def _resistor_h(ax, x0, x1, y, amp=0.16, n=5, lw=1.5):
    xs = [x0, x0 + (x1 - x0) * 0.18]
    ys = [y, y]
    body_x0 = xs[-1]
    body_x1 = x1 - (x1 - x0) * 0.18
    step = (body_x1 - body_x0) / (2 * n)
    for i in range(2 * n):
        xs.append(body_x0 + (i + 0.5) * step)
        ys.append(y + (amp if i % 2 == 0 else -amp))
    xs.extend([body_x1, x1])
    ys.extend([y, y])
    ax.plot(xs, ys, color="#111827", lw=lw, solid_joinstyle="round")


def _resistor_v(ax, x, y0, y1, amp=0.16, n=5, lw=1.5):
    ys = [y0, y0 + (y1 - y0) * 0.18]
    xs = [x, x]
    body_y0 = ys[-1]
    body_y1 = y1 - (y1 - y0) * 0.18
    step = (body_y1 - body_y0) / (2 * n)
    for i in range(2 * n):
        ys.append(body_y0 + (i + 0.5) * step)
        xs.append(x + (amp if i % 2 == 0 else -amp))
    ys.extend([body_y1, y1])
    xs.extend([x, x])
    ax.plot(xs, ys, color="#111827", lw=lw, solid_joinstyle="round")


def _cap_v(ax, x, y0, y1, w=0.34, gap=0.16, lw=1.6):
    ym = (y0 + y1) / 2
    ax.plot([x, x], [y0, ym + gap / 2], color="#111827", lw=lw)
    ax.plot([x, x], [ym - gap / 2, y1], color="#111827", lw=lw)
    ax.plot([x - w, x + w], [ym + gap / 2, ym + gap / 2], color="#111827", lw=2.0)
    ax.plot([x - w, x + w], [ym - gap / 2, ym - gap / 2], color="#111827", lw=2.0)


def _inductor_h(ax, x0, x1, y, r=0.22, n=4, lw=1.5):
    lead = (x1 - x0 - 2 * n * r) / 2
    ax.plot([x0, x0 + lead], [y, y], color="#111827", lw=lw)
    ax.plot([x1 - lead, x1], [y, y], color="#111827", lw=lw)
    th = np.linspace(0, np.pi, 40)
    for i in range(n):
        cx = x0 + lead + (2 * i + 1) * r
        ax.plot(cx - r * np.cos(th), y + r * np.sin(th), color="#111827", lw=lw)


def _gnd(ax, x, y, lw=1.5):
    ax.plot([x, x], [y, y - 0.18], color="#111827", lw=lw)
    ax.plot([x - 0.28, x + 0.28], [y - 0.18, y - 0.18], color="#111827", lw=lw)
    ax.plot([x - 0.18, x + 0.18], [y - 0.28, y - 0.28], color="#111827", lw=lw)
    ax.plot([x - 0.08, x + 0.08], [y - 0.38, y - 0.38], color="#111827", lw=lw)


def _nmos_v(ax, x, y_top, y_bot, lw=1.5):
    """Vertical N-channel enhancement MOSFET with body diode; gate lead on left."""
    ym = (y_top + y_bot) / 2
    # Drain & Source leads
    ax.plot([x, x], [y_top, ym + 0.30], color="#111827", lw=lw)
    ax.plot([x, x], [ym - 0.30, y_bot], color="#111827", lw=lw)
    # Channel segments
    for seg_y in [(ym + 0.18, ym + 0.36), (ym - 0.09, ym + 0.09), (ym - 0.36, ym - 0.18)]:
        ax.plot([x - 0.22, x - 0.22], seg_y, color="#111827", lw=2.0)
    # Drain/Source horizontal bridges
    ax.plot([x - 0.22, x], [ym + 0.30, ym + 0.30], color="#111827", lw=lw)
    ax.plot([x - 0.22, x], [ym - 0.30, ym - 0.30], color="#111827", lw=lw)
    ax.plot([x - 0.22, x], [ym, ym], color="#111827", lw=1.2)
    # Source arrow pointing left (toward channel)
    ax.annotate("", xy=(x - 0.22, ym), xytext=(x + 0.02, ym),
                arrowprops=dict(arrowstyle="-|>", lw=1.2, color="#111827", shrinkA=0, shrinkB=0))
    # Gate vertical bar & lead
    ax.plot([x - 0.36, x - 0.36], [ym - 0.32, ym + 0.32], color="#111827", lw=1.8)
    gate_pt = (x - 0.65, ym - 0.22)
    ax.plot([gate_pt[0], x - 0.36], [ym - 0.22, ym - 0.22], color="#111827", lw=lw)
    # Anti-parallel body diode indicator on right
    ax.plot([x, x + 0.32, x + 0.32, x], [ym - 0.34, ym - 0.34, ym + 0.34, ym + 0.34], color="#475569", lw=1.0)
    tri = mpatches.Polygon([[x + 0.20, ym - 0.08], [x + 0.44, ym - 0.08], [x + 0.32, ym + 0.12]],
                           closed=True, facecolor="#475569", edgecolor="#475569")
    ax.add_patch(tri)
    ax.plot([x + 0.20, x + 0.44], [ym + 0.12, ym + 0.12], color="#475569", lw=1.2)
    return gate_pt


def _dot(ax, x, y):
    ax.plot(x, y, "o", color="#111827", ms=4.5, zorder=5)


def draw_power_stage() -> None:
    fig, ax = plt.subplots(figsize=(11.4, 6.2))
    ax.set_xlim(-0.5, 16.0)
    ax.set_ylim(-0.2, 7.6)
    ax.set_aspect("equal")
    ax.axis("off")

    # Ground rail y = 2.6, top rail y = 6.6, SW rail y = 4.6
    y_gnd, y_sw, y_top = 2.6, 4.6, 6.6

    # Input source Vin at x = 1.4
    ax.plot([1.4, 1.4], [y_gnd, 4.15], color="#111827", lw=1.5)
    ax.plot([1.4, 1.4], [5.05, y_top], color="#111827", lw=1.5)
    circ = plt.Circle((1.4, 4.6), 0.45, facecolor="white", edgecolor="#111827", lw=1.5)
    ax.add_patch(circ)
    ax.text(1.4, 4.82, "+", ha="center", va="center", fontsize=11, fontweight="bold")
    ax.text(1.4, 4.35, "−", ha="center", va="center", fontsize=11, fontweight="bold")
    ax.text(0.80, 4.6, "$V_{in}$\n18–22 V\n(Nom: 20 V)", ha="right", va="center", fontsize=9.0)
    _gnd(ax, 1.4, y_gnd)

    # R_src (10 mOhm)
    ax.plot([1.4, 2.1], [y_top, y_top], color="#111827", lw=1.5)
    _resistor_h(ax, 2.1, 3.5, y_top)
    ax.text(2.8, y_top + 0.25, "$R_{src}$\n10 m$\\Omega$", ha="center", va="bottom", fontsize=8.8)
    ax.plot([3.5, 4.2], [y_top, y_top], color="#111827", lw=1.5)
    _dot(ax, 4.2, y_top)

    # Cin + ESR_in shunt leg at x = 4.2
    _cap_v(ax, 4.2, y_top, 4.7)
    ax.text(3.75, 5.65, "$C_{in}$\n100 $\\mu$F", ha="right", va="center", fontsize=8.8)
    _resistor_v(ax, 4.2, 4.7, y_gnd)
    ax.text(3.75, 3.65, "$R_{ESR,in}$\n20 m$\\Omega$", ha="right", va="center", fontsize=8.8)
    _gnd(ax, 4.2, y_gnd)

    # Top bus to QH drain at x = 6.7
    ax.plot([4.2, 6.7], [y_top, y_top], color="#111827", lw=1.5)
    gh_pt = _nmos_v(ax, 6.7, y_top, y_sw)
    ax.text(7.25, 5.65, "$Q_H$\nBSC093N04LSG\n(40 V, 9.3 m$\\Omega$)", ha="left", va="center", fontsize=8.7)

    # Switching node SW
    _dot(ax, 6.7, y_sw)
    ax.text(7.15, y_sw + 0.20, "$SW$", ha="left", va="bottom", fontsize=9.0, fontweight="bold")

    # Low-side MOSFET QL at x = 6.7
    gl_pt = _nmos_v(ax, 6.7, y_sw, y_gnd)
    ax.text(7.25, 3.60, "$Q_L$\nBSC059N04LSG\n(40 V, 5.9 m$\\Omega$)", ha="left", va="center", fontsize=8.7)
    _gnd(ax, 6.7, y_gnd)

    # Inductor L1 + DCR from SW (x=6.7) to Vo node (x=12.4)
    ax.plot([6.7, 8.2], [y_sw, y_sw], color="#111827", lw=1.5)
    _inductor_h(ax, 8.2, 10.1, y_sw)
    ax.text(9.15, y_sw + 0.30, "$L_1$\n12 $\\mu$H", ha="center", va="bottom", fontsize=8.8)
    _resistor_h(ax, 10.1, 11.6, y_sw)
    ax.text(10.85, y_sw + 0.25, "$R_{DCR}$\n25 m$\\Omega$", ha="center", va="bottom", fontsize=8.8)
    ax.plot([11.6, 12.4], [y_sw, y_sw], color="#111827", lw=1.5)
    ax.annotate("", xy=(12.15, y_sw), xytext=(11.75, y_sw),
                arrowprops=dict(arrowstyle="-|>", lw=1.4, color="#b91c1c"))
    ax.text(11.95, y_sw + 0.20, "$i_L$", ha="center", va="bottom", fontsize=9.0, color="#b91c1c", fontweight="bold")
    _dot(ax, 12.4, y_sw)

    # Output capacitor Co + ESR_o at x = 12.4
    _cap_v(ax, 12.4, y_sw, 3.7)
    ax.text(12.85, 4.15, "$C_o$\n100 $\\mu$F", ha="left", va="center", fontsize=8.8)
    _resistor_v(ax, 12.4, 3.7, y_gnd)
    ax.text(12.85, 3.15, "$R_{ESR,o}$\n15 m$\\Omega$", ha="left", va="center", fontsize=8.8)
    _gnd(ax, 12.4, y_gnd)

    # Load Ro at x = 14.3
    ax.plot([12.4, 14.3], [y_sw, y_sw], color="#111827", lw=1.5)
    _dot(ax, 14.3, y_sw)
    ax.text(14.3, y_sw + 0.22, "$V_o = 5.00\\text{ V}$", ha="center", va="bottom", fontsize=9.2, fontweight="bold", color="#0f172a")
    _resistor_v(ax, 14.3, y_sw, y_gnd)
    ax.text(14.65, 3.60, "$R_o$\n1 $\\Omega$ (5 A)\n5 $\\Omega$ (1 A)", ha="left", va="center", fontsize=8.8)
    _gnd(ax, 14.3, y_gnd)

    # External Control & Driver Block cleanly at the bottom
    bx0, bx1, by0, by1 = 3.6, 12.6, 0.25, 1.75
    rect = mpatches.FancyBboxPatch(
        (bx0, by0), bx1 - bx0, by1 - by0,
        boxstyle="round,pad=0.05,rounding_size=0.15",
        facecolor="#f4f7fb", edgecolor="#1e293b", linewidth=1.4
    )
    ax.add_patch(rect)
    ax.text(
        (bx0 + bx1) / 2, (by0 + by1) / 2,
        "Harici PI Kontrol ve Çakışmasız Gate Sürücü Bloğu\n"
        "Soft-Start (1.5 ms) • Ölçüm Gürültüsü + RC Süzgeç • Anti-Windup PI\n"
        "7.5 A Akım Sınırı • 200 kHz PWM • 50 ns Ölü Zaman & Bootstrap",
        ha="center", va="center", fontsize=7.8, color="#0f172a", fontweight="bold"
    )

    # Gate drive GH -> gh_pt
    x_gh = 5.2
    ax.plot([x_gh, x_gh, gh_pt[0]], [by1, gh_pt[1], gh_pt[1]], color="#15803d", lw=1.3)
    ax.annotate("", xy=gh_pt, xytext=(gh_pt[0] - 0.3, gh_pt[1]),
                arrowprops=dict(arrowstyle="-|>", lw=1.3, color="#15803d"))
    ax.text(x_gh - 0.12, gh_pt[1] + 0.14, "$G_H$", ha="right", va="bottom", fontsize=8.8, color="#15803d", fontweight="bold")

    # Gate drive GL -> gl_pt
    x_gl = 5.65
    ax.plot([x_gl, x_gl, gl_pt[0]], [by1, gl_pt[1], gl_pt[1]], color="#15803d", lw=1.3)
    ax.annotate("", xy=gl_pt, xytext=(gl_pt[0] - 0.3, gl_pt[1]),
                arrowprops=dict(arrowstyle="-|>", lw=1.3, color="#15803d"))
    ax.text(x_gl - 0.12, gl_pt[1] + 0.14, "$G_L$", ha="right", va="bottom", fontsize=8.8, color="#15803d", fontweight="bold")

    # SW reference line
    ax.plot([7.75, 7.75, 9.7, 9.7], [y_sw, 2.25, 2.25, by1], color="#6b21a8", lw=1.1, ls=":")
    ax.text(8.7, 2.32, "$SW$ referansı", ha="center", va="bottom", fontsize=7.9, color="#6b21a8")

    # iL sense dashed line
    ax.plot([11.8, 11.8, 11.2, 11.2], [y_sw, 2.1, 2.1, by1], color="#b91c1c", lw=1.2, ls="--")
    ax.annotate("", xy=(11.2, by1), xytext=(11.2, by1 + 0.25),
                arrowprops=dict(arrowstyle="-|>", lw=1.2, color="#b91c1c"))
    ax.text(11.1, 1.92, "$i_L$ algılama", ha="right", va="bottom", fontsize=8.0, color="#b91c1c")

    # Vo feedback dashed line from x=15.3 down around Ro into right side of block
    fbx, fby = 15.5, (by0 + by1) / 2
    ax.plot([14.3, fbx, fbx, bx1], [y_sw, y_sw, fby, fby], color="#1d4ed8", lw=1.2, ls="--")
    ax.annotate("", xy=(bx1, fby), xytext=(bx1 + 0.35, fby),
                arrowprops=dict(arrowstyle="-|>", lw=1.2, color="#1d4ed8"))
    ax.text(14.1, fby + 0.14, "Gerilim Geri Beslemesi ($V_o$)", ha="center", va="bottom", fontsize=8.1, color="#1d4ed8")

    ax.set_title(
        "LTspice Ortamında Kurulan Senkron Buck Güç Katı ve Harici Kontrol Bağlantısı",
        fontsize=11.2, fontweight="bold", pad=6
    )
    fig.savefig(PLOTS / "sema_guc_kati.png", dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def draw_control_block() -> None:
    fig, ax = plt.subplots(figsize=(11.2, 4.8))
    ax.set_xlim(0, 15.2)
    ax.set_ylim(0.3, 6.2)
    ax.axis("off")

    def box(x, y, w, h, title, sub="", fc="#f8fafc", ec="#1e293b"):
        rect = mpatches.FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.06,rounding_size=0.14",
            facecolor=fc, edgecolor=ec, linewidth=1.35
        )
        ax.add_patch(rect)
        if sub:
            ax.text(x + w / 2, y + h * 0.69, title, ha="center", va="center",
                    fontsize=8.6, fontweight="bold", color="#0f172a")
            ax.text(x + w / 2, y + h * 0.27, sub, ha="center", va="center",
                    fontsize=7.7, color="#334155")
        else:
            ax.text(x + w / 2, y + h / 2, title, ha="center", va="center",
                    fontsize=8.6, fontweight="bold", color="#0f172a")

    def arrow(x0, y0, x1, y1, lbl="", lx=0.0, ly=0.20, col="#1e293b"):
        ax.annotate(
            "", xy=(x1, y1), xytext=(x0, y0),
            arrowprops=dict(arrowstyle="-|>", lw=1.3, color=col, shrinkA=0, shrinkB=0)
        )
        if lbl:
            ax.text((x0 + x1) / 2 + lx, (y0 + y1) / 2 + ly, lbl,
                    ha="center", va="center", fontsize=8.1, color=col)

    box(0.3, 4.35, 2.3, 1.35, "Soft-Start", "0 → 5.0 V (1.5 ms)", fc="#eff6ff", ec="#1d4ed8")

    circ = plt.Circle((3.45, 5.025), 0.28, facecolor="white", edgecolor="#1e293b", lw=1.35)
    ax.add_patch(circ)
    ax.text(3.45, 5.025, "Σ", ha="center", va="center", fontsize=11, fontweight="bold")
    ax.text(3.06, 5.24, "+", fontsize=9.5, fontweight="bold")
    ax.text(3.60, 4.58, "−", fontsize=10.5, fontweight="bold")

    box(0.3, 2.05, 2.5, 1.35, "Ölçüm Gürültüsü\n+ RC Süzgeç", "~10 mVpp gürültü\nfc ≈ 72 kHz", fc="#fefce8", ec="#a16207")
    box(4.25, 4.35, 2.7, 1.35, "Anti-Windup PI\nKontrolcüsü", "Kp = 5.0 A/V\nKi = 50 000 A/(V·s)", fc="#f0fdf4", ec="#15803d")
    box(4.25, 2.05, 2.7, 1.35, "Eğim Kompanzasyonu\n+ Akım Sınırı", "ma = 0.30 A/µs\nIlim = 7.5 A", fc="#fff7ed", ec="#c2410c")
    box(7.6, 3.20, 2.6, 1.35, "200 kHz Akım-Modlu\nSR-Latch PWM", "Dmax = 0.85 koruma", fc="#f8fafc", ec="#1e293b")
    box(10.8, 3.20, 2.9, 1.35, "Çakışmasız Ölü Zaman\nve Gate Sürücü", "t_dead = 50 ns (10 V)\nBootstrap Üst + Alt", fc="#faf5ff", ec="#6b21a8")

    arrow(2.6, 5.025, 3.17, 5.025, "$V_{ref,ss}$", ly=0.24)

    ax.text(0.15, 1.25, "$V_o$", fontsize=9.2, fontweight="bold", color="#1d4ed8")
    ax.plot([0.50, 1.55, 1.55], [1.25, 1.25, 1.90], color="#1d4ed8", lw=1.3)
    arrow(1.55, 1.85, 1.55, 2.05, "", col="#1d4ed8")

    ax.plot([2.8, 3.45], [2.725, 2.725], color="#1e293b", lw=1.3)
    arrow(3.45, 2.725, 3.45, 4.745, "$V_{o,filt}$", lx=-0.46, ly=0.0)

    arrow(3.73, 5.025, 4.25, 5.025, "$e(t)$", ly=0.24)

    ax.plot([6.95, 7.28, 7.28], [5.025, 5.025, 4.15], color="#15803d", lw=1.3)
    arrow(7.28, 4.15, 7.60, 4.15, "$I_{ref}$", lx=-0.15, ly=0.32, col="#15803d")

    ax.text(3.75, 1.00, "$i_L$ (Bobin Akımı)", fontsize=8.8, fontweight="bold", color="#b91c1c", ha="right")
    ax.plot([3.85, 5.60, 5.60], [1.00, 1.00, 1.90], color="#b91c1c", lw=1.3)
    arrow(5.60, 1.85, 5.60, 2.05, "", col="#b91c1c")

    ax.plot([6.95, 7.28, 7.28], [2.725, 2.725, 3.55], color="#c2410c", lw=1.3)
    arrow(7.28, 3.55, 7.60, 3.55, "", col="#c2410c")

    arrow(10.2, 3.875, 10.8, 3.875, "PWM", ly=0.22)

    arrow(13.7, 4.18, 14.25, 4.18, "", col="#15803d")
    ax.text(14.32, 4.18, "$G_H$ (SW ref.)", fontsize=8.3, ha="left", va="center", color="#15803d", fontweight="bold")
    arrow(13.7, 3.55, 14.25, 3.55, "", col="#15803d")
    ax.text(14.32, 3.55, "$G_L$ (GND ref.)", fontsize=8.3, ha="left", va="center", color="#15803d", fontweight="bold")

    ax.set_title(
        "Harici Kontrol ve Çakışmasız Ölü Zamanlı Gate Sürücü İç Yapısı",
        fontsize=11, fontweight="bold", pad=6
    )
    fig.savefig(PLOTS / "sema_kontrol.png", dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main() -> None:
    PLOTS.mkdir(parents=True, exist_ok=True)
    draw_power_stage()
    print("[SCHEM] plots/sema_guc_kati.png")
    draw_control_block()
    print("[SCHEM] plots/sema_kontrol.png")


if __name__ == "__main__":
    main()
