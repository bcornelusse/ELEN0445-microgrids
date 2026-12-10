"""
Generate crisp vector PDF figures for ELEN0445 Lecture 5:
"DC-DC Converters, Chargers & Rectifiers"

All figures use the ULiège / trigon Beamer color palette and are saved in
slides/5_dcdc_rectifiers_and_chargers/images/generated/.
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
from scipy import optimize, signal
import matplotlib as mpl
import matplotlib.pyplot as plt

# ---------------------------------------------------------------------------
# Color palette matching beamerthemetrigon.sty + course macros
# ---------------------------------------------------------------------------
T_TEAL = "#00707F"       # tGreenBlue
T_TEAL_L = "#5FA4B0"     # tGreenBlueLight
T_ORANGE = "#F07F3C"     # tOrange
T_AMBER = "#F8AA00"      # tYellowOrange
T_RED = "#D12239"        # myRed
T_DARK = "#232931"       # tDarkBg
T_GRAY = "#6B7280"       # neutral slate gray
T_BG_WARM = "#F3F4F6"    # soft card fill

OUT_DIR = Path(__file__).resolve().parent / "images" / "generated"


def setup_style() -> None:
    mpl.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans", "Helvetica", "Arial"],
        "font.size": 10,
        "axes.titlesize": 11,
        "axes.titleweight": "bold",
        "axes.labelsize": 10,
        "axes.edgecolor": T_DARK,
        "axes.linewidth": 0.8,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "grid.linestyle": "--",
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "legend.fontsize": 8.5,
        "legend.framealpha": 0.92,
        "legend.edgecolor": "#D1D5DB",
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.dpi": 300,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.06,
    })


def save_fig(fig: plt.Figure, name: str) -> None:
    path = OUT_DIR / f"{name}.pdf"
    fig.savefig(path)
    plt.close(fig)


# ---------------------------------------------------------------------------
# 1. Switch Losses (Ideal vs Realistic)
# ---------------------------------------------------------------------------
def make_switch_losses() -> None:
    t = np.linspace(0, 10, 2000)
    v_id = np.where((t >= 2.2) & (t <= 7.0), 0.0, 1.0)
    i_id = np.where((t >= 2.2) & (t <= 7.0), 1.0, 0.0)
    p_id = v_id * i_id

    v_real = np.ones_like(t)
    mask_on_v = (t >= 2.4) & (t <= 3.2)
    mask_mid = (t > 3.2) & (t < 6.5)
    mask_off_v = (t >= 6.5) & (t <= 7.3)
    v_real[mask_on_v] = 1.0 - 0.92 * (t[mask_on_v] - 2.4) / 0.8
    v_real[mask_mid] = 0.08
    v_real[mask_off_v] = 0.08 + 0.92 * (t[mask_off_v] - 6.5) / 0.8

    i_real = np.zeros_like(t)
    mask_on_i = (t >= 2.0) & (t <= 2.8)
    mask_mid_i = (t > 2.8) & (t < 6.9)
    mask_off_i = (t >= 6.9) & (t <= 7.7)
    i_real[mask_on_i] = (t[mask_on_i] - 2.0) / 0.8
    i_real[mask_mid_i] = 1.0
    i_real[mask_off_i] = 1.0 - (t[mask_off_i] - 6.9) / 0.8

    p_real = v_real * i_real

    fig, axes = plt.subplots(1, 2, figsize=(8.6, 2.75), sharey=True)
    for ax, v, i, p, title in [
        (axes[0], v_id, i_id, p_id, "Ideal Switch (Zero Loss)"),
        (axes[1], v_real, i_real, p_real, "Realistic Switch (Conduction + Switching Losses)"),
    ]:
        ax.plot(t, v, color=T_TEAL, lw=2.0, label=r"$v_{\mathrm{sw}}(t)$ (norm.)")
        ax.plot(t, i, color=T_ORANGE, lw=2.0, label=r"$i_{\mathrm{sw}}(t)$ (norm.)")
        ax.fill_between(t, 0, p, color=T_RED, alpha=0.28, label=r"$p_{\mathrm{loss}}(t) = v \cdot i$")
        ax.plot(t, p, color=T_RED, lw=1.3, ls="--")
        ax.set_title(title)
        ax.set_xlabel(r"Time ($\mu\mathrm{s}$)")
        ax.set_xlim(0.5, 9.5)
        ax.set_ylim(-0.08, 1.18)

    axes[0].set_ylabel("Normalized Amplitude")
    axes[0].text(4.6, 0.52, "Instantaneous\ntransitions\n$P_{\\mathrm{loss}} = 0$", ha="center",
                 fontsize=8.5, color=T_DARK, bbox=dict(boxstyle="round,pad=0.3", fc=T_BG_WARM, ec="none"))

    axes[1].annotate("Turn-on\noverlap", xy=(2.6, 0.45), xytext=(1.0, 0.72),
                     arrowprops=dict(arrowstyle="->", color=T_RED, lw=1.0),
                     fontsize=8, color=T_RED, fontweight="bold")
    axes[1].annotate("Turn-off\noverlap", xy=(7.1, 0.45), xytext=(7.85, 0.72),
                     arrowprops=dict(arrowstyle="->", color=T_RED, lw=1.0),
                     fontsize=8, color=T_RED, fontweight="bold")
    axes[1].annotate(r"ON-drop $v_{\mathrm{on}}$", xy=(4.8, 0.08), xytext=(4.8, 0.34),
                     ha="center", arrowprops=dict(arrowstyle="->", color=T_TEAL, lw=1.0),
                     fontsize=8, color=T_TEAL, fontweight="bold")
    axes[1].text(4.8, 0.75, r"$P_{\mathrm{sw}} = (E_{\mathrm{on}} + E_{\mathrm{off}})\,f_{\mathrm{sw}}$",
                 ha="center", fontsize=8.5, color=T_DARK,
                 bbox=dict(boxstyle="round,pad=0.3", fc="#FEE2E2", ec=T_RED, lw=0.7))

    axes[0].legend(loc="center left", bbox_to_anchor=(0.02, 0.52), frameon=True, fontsize=7.8)
    fig.tight_layout()
    save_fig(fig, "switch_losses")


# ---------------------------------------------------------------------------
# 2. Semiconductor Operating Map (Power vs Frequency)
# ---------------------------------------------------------------------------
def make_semiconductor_map() -> None:
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    ax.set_xscale("log")
    ax.set_yscale("log")

    regions = [
        (4e2, 2e6, 2.2, 3.0, -25, T_GRAY, "Thyristor / GTO / SCR"),
        (1.5e4, 8e4, 2.4, 3.2, -25, T_TEAL, "Si IGBT"),
        (1.5e5, 3e3, 2.5, 2.8, -22, T_ORANGE, "Si MOSFET"),
        (2e5, 1.5e5, 2.2, 2.4, -20, T_RED, "SiC MOSFET"),
        (2e6, 2e3, 2.0, 2.1, -18, T_AMBER, "GaN HEMT"),
    ]

    theta = np.linspace(0, 2 * np.pi, 120)
    for cf, cp, w_dec, h_dec, ang_deg, col, _ in regions:
        ang = np.deg2rad(ang_deg)
        u = 0.5 * w_dec * np.cos(theta)
        v = 0.5 * h_dec * np.sin(theta)
        xr = u * np.cos(ang) - v * np.sin(ang)
        yr = u * np.sin(ang) + v * np.cos(ang)
        fx = cf * (10.0 ** xr)
        py = cp * (10.0 ** yr)
        ax.fill(fx, py, color=col, alpha=0.18)
        ax.plot(fx, py, color=col, lw=1.6)

    ax.text(3.5e2, 3.5e6, "Thyristor / GTO\n(Line-commutated)", color=T_DARK, fontsize=8.5,
            fontweight="bold", ha="center", va="center")
    ax.text(1.1e4, 4.0e4, "Si IGBT\n(5–20 kHz, kW–MW)", color=T_TEAL, fontsize=8.5,
            fontweight="bold", ha="center", va="center")
    ax.text(1.5e5, 1.2e3, "Si MOSFET\n(< 200 V, kW)", color=T_ORANGE, fontsize=8.5,
            fontweight="bold", ha="center", va="center")
    ax.text(2.4e5, 3.0e5, "SiC MOSFET\n(Wide-bandgap)", color=T_RED, fontsize=8.5,
            fontweight="bold", ha="center", va="center")
    ax.text(2.0e6, 2.0e3, "GaN\n(MHz)", color="#B45309", fontsize=8.5,
            fontweight="bold", ha="center", va="center")

    ax.set_xlim(50, 2e7)
    ax.set_ylim(30, 1e8)
    ax.set_xlabel("Switching Frequency $f_{\\mathrm{sw}}$ (Hz)")
    ax.set_ylabel("Power Rating (W)")
    ax.set_title("Power Semiconductor Operating Envelope")
    ax.grid(True, which="major", alpha=0.28)
    fig.tight_layout()
    save_fig(fig, "semiconductor_map")


# ---------------------------------------------------------------------------
# 3. Single-Phase Rectifiers
# ---------------------------------------------------------------------------
def make_rectifiers_1ph() -> None:
    f = 50.0
    t = np.linspace(0, 0.04, 4000)
    vp = 10.0
    vf = 0.7
    v_in = vp * np.sin(2 * np.pi * f * t)

    def sim_filtered(full_bridge: bool):
        tau = 0.045
        dt = t[1] - t[0]
        v_out = np.zeros_like(t)
        i_in = np.zeros_like(t)
        v_drop = 2 * vf if full_bridge else vf
        vc = 0.0
        for k in range(len(t)):
            vin_k = abs(v_in[k]) if full_bridge else v_in[k]
            if vin_k - v_drop > vc:
                vc_new = vin_k - v_drop
                i_cap = (vc_new - vc) / dt * 0.0045
                i_mag = vc_new / 10.0 + i_cap
                i_in[k] = i_mag * np.sign(v_in[k]) if full_bridge else i_mag
                vc = vc_new
            else:
                vc = vc * np.exp(-dt / tau)
                i_in[k] = 0.0
            v_out[k] = vc
        return v_out, i_in

    v_hw = np.maximum(0.0, v_in - vf)
    v_fw = np.maximum(0.0, np.abs(v_in) - 2 * vf)
    v_hw_f, i_hw_f = sim_filtered(full_bridge=False)
    v_fw_f, i_fw_f = sim_filtered(full_bridge=True)

    fig, axes = plt.subplots(2, 2, figsize=(7.4, 4.5), sharex=True, sharey=True)
    panels = [
        (axes[0, 0], v_hw, None, f"Half-Wave (Unfiltered)\n$V_{{dc}} \\approx {np.mean(v_hw):.2f}$ V"),
        (axes[0, 1], v_hw_f, i_hw_f, f"Half-Wave + C Filter\n$V_{{dc}} \\approx {np.mean(v_hw_f[1000:]):.2f}$ V (pulsed $i_{{in}}$)"),
        (axes[1, 0], v_fw, None, f"Full-Bridge (Unfiltered)\n$V_{{dc}} \\approx {np.mean(v_fw):.2f}$ V"),
        (axes[1, 1], v_fw_f, i_fw_f, f"Full-Bridge + C Filter\n$V_{{dc}} \\approx {np.mean(v_fw_f[1000:]):.2f}$ V (low ripple, poor PF)"),
    ]

    for ax, v_out, i_in, title in panels:
        ax.plot(t * 1e3, v_in, color=T_TEAL_L, lw=1.2, alpha=0.85, label=r"$v_{\mathrm{ac}}(t)$")
        ax.plot(t * 1e3, v_out, color=T_ORANGE, lw=2.0, label=r"$v_{\mathrm{dc}}(t)$")
        dc_val = np.mean(v_out[1000:])
        ax.axhline(dc_val, color=T_DARK, lw=1.0, ls=":", label=f"Mean ({dc_val:.1f} V)")
        if i_in is not None:
            i_scaled = i_in / max(np.max(np.abs(i_in)), 1e-6) * 7.5
            ax.plot(t * 1e3, i_scaled, color=T_RED, lw=1.1, alpha=0.85, label=r"$i_{\mathrm{ac}}(t)$ (scaled)")
        ax.set_title(title, fontsize=9.5)
        ax.set_ylim(-11.2, 11.5)
        ax.set_xlim(0, 40)

    axes[0, 0].set_ylabel("Voltage (V)")
    axes[1, 0].set_ylabel("Voltage (V)")
    axes[1, 0].set_xlabel("Time (ms)")
    axes[1, 1].set_xlabel("Time (ms)")
    axes[0, 1].legend(loc="lower right", fontsize=7.5, ncol=2)
    axes[1, 0].legend(loc="lower right", fontsize=7.5)
    fig.tight_layout()
    save_fig(fig, "rectifiers_1ph")


# ---------------------------------------------------------------------------
# 4. Three-Phase 6-Pulse Rectifier
# ---------------------------------------------------------------------------
def make_rectifier_3ph() -> None:
    f = 50.0
    t = np.linspace(0, 0.025, 2500)
    wt = 2 * np.pi * f * t
    v_ll_rms = 400.0
    v_ll_pk = v_ll_rms * np.sqrt(2)

    vab = v_ll_pk * np.sin(wt + np.pi / 6)
    vbc = v_ll_pk * np.sin(wt - np.pi / 2)
    vca = v_ll_pk * np.sin(wt + 5 * np.pi / 6)

    ll_all = np.vstack([vab, -vab, vbc, -vbc, vca, -vca])
    v_dc_6p = np.max(ll_all, axis=0)
    v_dc_mean = np.mean(v_dc_6p)

    fig, ax = plt.subplots(figsize=(6.4, 3.5))
    for sig in ll_all:
        ax.plot(t * 1e3, sig, color=T_TEAL_L, lw=0.85, alpha=0.45)
    ax.plot(t * 1e3, ll_all[0], color=T_TEAL_L, lw=0.9, alpha=0.65, label=r"$\pm v_{ab}, \pm v_{bc}, \pm v_{ca}$")
    ax.plot(t * 1e3, v_dc_6p, color=T_ORANGE, lw=2.4, label=r"6-pulse output $v_{\mathrm{dc}}(t)$")
    ax.axhline(v_dc_mean, color=T_DARK, lw=1.2, ls="--",
               label=rf"Mean $V_{{\mathrm{{dc}}}} \approx 1.35\,V_{{\mathrm{{LL}}}} = {v_dc_mean:.0f}\,\mathrm{{V}}$")

    ax.annotate("6 pulses / cycle\n($300\\,\\mathrm{Hz}$ ripple, $13.4\\%$ p-p)",
                xy=(11.6, 510), xytext=(12.5, 200),
                arrowprops=dict(arrowstyle="->", color=T_DARK, lw=1.0),
                fontsize=8.5, color=T_DARK,
                bbox=dict(boxstyle="round,pad=0.3", fc=T_BG_WARM, ec="#D1D5DB"))

    ax.set_xlim(0, 25)
    ax.set_ylim(-600, 650)
    ax.set_xlabel("Time (ms)")
    ax.set_ylabel("Voltage (V)")
    ax.set_title(r"$3\phi$ 6-Pulse Diode Rectifier ($V_{\mathrm{LL,rms}} = 400\,\mathrm{V}$, $50\,\mathrm{Hz}$)")
    ax.legend(loc="lower right", fontsize=8)
    fig.tight_layout()
    save_fig(fig, "rectifier_3ph_6pulse")


# ---------------------------------------------------------------------------
# 5. DC-DC PWM & Buck/Boost CCM Waveforms
# ---------------------------------------------------------------------------
def make_dcdc_pwm_waveforms() -> None:
    f_sw = 20e3
    T_sw = 1.0 / f_sw
    t = np.linspace(0, 3 * T_sw, 1800)
    D = 0.50
    carrier = signal.sawtooth(2 * np.pi * f_sw * t, width=0.5) * 0.5 + 0.5
    q = (D >= carrier).astype(float)

    L_buck = 120e-6
    v_in_b = 48.0
    v_out_b = D * v_in_b
    i_l_buck = np.zeros_like(t)
    i_val = 2.5
    dt = t[1] - t[0]
    for k in range(len(t)):
        di = ((v_in_b - v_out_b) / L_buck if q[k] > 0.5 else -v_out_b / L_buck) * dt
        i_val += di
        i_l_buck[k] = i_val
    i_l_buck -= np.mean(i_l_buck) - 5.0

    L_boost = 120e-6
    v_in_bo = 24.0
    v_out_bo = v_in_bo / (1.0 - D)
    i_l_boost = np.zeros_like(t)
    i_val = 7.5
    for k in range(len(t)):
        di = (v_in_bo / L_boost if q[k] > 0.5 else (v_in_bo - v_out_bo) / L_boost) * dt
        i_val += di
        i_l_boost[k] = i_val
    i_l_boost -= np.mean(i_l_boost) - 10.0

    fig, axes = plt.subplots(2, 1, figsize=(6.2, 4.3), sharex=True)
    t_us = t * 1e6

    axes[0].plot(t_us, carrier, color=T_GRAY, lw=1.4, label="Triangular carrier")
    axes[0].axhline(D, color=T_ORANGE, lw=1.8, ls="--", label=f"Duty cycle $D = {D:.2f}$")
    axes[0].step(t_us, q, where="post", color=T_TEAL, lw=2.0, label="Gate signal $q(t)$")
    axes[0].set_ylabel("Norm. Signal")
    axes[0].set_ylim(-0.1, 1.25)
    axes[0].set_title(r"PWM Generation ($f_{\mathrm{sw}} = 20\,\mathrm{kHz}$) & CCM Inductor Current")
    axes[0].legend(loc="upper right", ncol=3, fontsize=7.8)

    axes[1].plot(t_us, i_l_buck, color=T_TEAL, lw=2.0, label=r"Buck $i_L(t)$ ($48\to 24\,\mathrm{V}$)")
    axes[1].plot(t_us, i_l_boost, color=T_ORANGE, lw=2.0, label=r"Boost $i_L(t)$ ($24\to 48\,\mathrm{V}$)")
    axes[1].set_xlabel(r"Time ($\mu\mathrm{s}$)")
    axes[1].set_ylabel("Inductor Current $i_L$ (A)")
    axes[1].set_xlim(0, 150)
    axes[1].set_ylim(0, 15.0)
    axes[1].legend(loc="lower right", fontsize=8)

    fig.tight_layout()
    save_fig(fig, "dcdc_pwm_waveforms")


# ---------------------------------------------------------------------------
# 6. PV 5-Parameter Single-Diode Solver + MPPT Figures
# ---------------------------------------------------------------------------
def pv_iv_curve(
    G: float = 1000.0,
    T_c: float = 25.0,
    n_cells: int = 60,
    I_sc_stc: float = 13.7,
    V_oc_stc: float = 37.2,
    alpha_i: float = 0.0005,
    beta_v: float = -0.0029,
    R_s: float = 0.22,
    R_sh: float = 350.0,
    n_id: float = 1.15,
    n_pts: int = 240,
):
    """Solve 5-parameter single-diode equation for realistic ~400 Wp Si module."""
    k_b = 1.380649e-23
    q_e = 1.602176634e-19
    T_k = T_c + 273.15
    T_stc = 298.15
    Vt = n_cells * n_id * k_b * T_k / q_e

    I_L = I_sc_stc * (G / 1000.0) * (1.0 + alpha_i * (T_c - 25.0))
    V_oc_est = max(1.0, V_oc_stc * (1.0 + beta_v * (T_c - 25.0)) + Vt * np.log(max(G / 1000.0, 1e-3)))

    Vt_stc = n_cells * n_id * k_b * T_stc / q_e
    I_0_stc = (I_sc_stc - V_oc_stc / R_sh) / (np.exp(V_oc_stc / Vt_stc) - 1.0)
    Eg = 1.12 * q_e
    I_0 = I_0_stc * ((T_k / T_stc) ** 3) * np.exp((Eg / (n_id * k_b)) * (1.0 / T_stc - 1.0 / T_k))

    def f_i(I, V):
        arg = np.clip((V + I * R_s) / Vt, -50.0, 80.0)
        return I_L - I_0 * (np.exp(arg) - 1.0) - (V + I * R_s) / R_sh - I

    V_oc = optimize.brentq(lambda V: f_i(0.0, V), 0.1, V_oc_est * 1.25)
    V_grid = np.linspace(0.0, V_oc, n_pts)
    I_grid = np.zeros_like(V_grid)
    for idx, V in enumerate(V_grid):
        I_grid[idx] = optimize.brentq(lambda I: f_i(I, V), -0.2, I_L * 1.1 + 0.5)
    I_grid = np.maximum(0.0, I_grid)
    P_grid = V_grid * I_grid
    return V_grid, I_grid, P_grid


def make_pv_mppt_figures() -> None:
    V, I, P = pv_iv_curve(G=1000.0, T_c=25.0)
    idx_mpp = np.argmax(P)
    v_mpp, i_mpp = V[idx_mpp], I[idx_mpp]
    r_mpp = v_mpp / i_mpp

    fig, ax = plt.subplots(figsize=(5.6, 3.6))
    v_line = np.linspace(0, 40, 200)
    i_line_mpp = v_line / r_mpp
    i_line_low = v_line / (0.45 * r_mpp)
    i_line_high = v_line / (2.4 * r_mpp)

    ax.fill_between(V[V <= v_mpp], 0, I[V <= v_mpp], color=T_ORANGE, alpha=0.14)
    ax.fill_between(V[V >= v_mpp], 0, I[V >= v_mpp], color=T_TEAL, alpha=0.14)
    ax.plot(V, I, color=T_DARK, lw=2.3, label="PV $I\\text{--}V$ curve")
    ax.plot(v_line, i_line_mpp, color=T_RED, lw=1.6, ls="--", label=r"Optimal load $R_{\mathrm{mpp}} = V_{\mathrm{mpp}}/I_{\mathrm{mpp}}$")
    ax.plot(v_line, i_line_low, color=T_ORANGE, lw=1.2, ls=":", label=r"$R_0 < R_{\mathrm{mpp}}$ (Buck: $R_{\mathrm{in}}=R_0/D^2$)")
    ax.plot(v_line, i_line_high, color=T_TEAL, lw=1.2, ls=":", label=r"$R_0 > R_{\mathrm{mpp}}$ (Boost: $R_{\mathrm{in}}=R_0(1-D)^2$)")
    ax.scatter([v_mpp], [i_mpp], color=T_RED, s=55, zorder=5)
    ax.text(v_mpp - 2.5, i_mpp + 1.0, "MPP", color=T_RED, fontweight="bold", fontsize=9)
    ax.text(9.8, 6.2, "$R_0 < R_{\\mathrm{mpp}}$\n(Current source)", color="#C2410C", fontsize=8, ha="center")
    ax.text(29.0, 2.3, "$R_0 > R_{\\mathrm{mpp}}$\n(Voltage region)", color=T_TEAL, fontsize=8, ha="center")
    ax.set_xlim(0, 40)
    ax.set_ylim(0, 15.5)
    ax.set_xlabel("PV Voltage $V$ (V)")
    ax.set_ylabel("PV Current $I$ (A)")
    ax.set_title("Load-Line Matching via DC–DC Converter")
    ax.legend(loc="upper right", fontsize=7.2)
    fig.tight_layout()
    save_fig(fig, "pv_mppt_impedance")

    V_600, I_600, P_600 = pv_iv_curve(G=600.0, T_c=25.0)
    V_1k, I_1k, P_1k = pv_iv_curve(G=1000.0, T_c=25.0)
    n_steps = 60
    p_true = np.array([np.max(P_600) if k < 25 else np.max(P_1k) for k in range(n_steps)])

    def eval_iv(v_val, k):
        Va, Ia, _ = (V_600, I_600, P_600) if k < 25 else (V_1k, I_1k, P_1k)
        i_val = float(np.interp(v_val, Va, Ia))
        return i_val, v_val * i_val

    dv = 0.55
    v_po = np.zeros(n_steps)
    p_po = np.zeros(n_steps)
    v_curr = 26.0
    direction = 1.0
    i_prev, p_prev = eval_iv(v_curr, 0)
    for k in range(n_steps):
        v_curr = np.clip(v_curr + direction * dv, 15.0, 36.0)
        i_new, p_new = eval_iv(v_curr, k)
        if p_new < p_prev:
            direction *= -1.0
        v_po[k], p_po[k] = v_curr, p_new
        i_prev, p_prev = i_new, p_new

    v_ic = np.zeros(n_steps)
    p_ic = np.zeros(n_steps)
    v_curr = 26.0
    v_prev = v_curr - 0.5
    i_prev, _ = eval_iv(v_prev, 0)
    for k in range(n_steps):
        i_new, p_new = eval_iv(v_curr, k)
        dV = v_curr - v_prev
        dI = i_new - i_prev
        v_prev, i_prev = v_curr, i_new
        if abs(dV) < 1e-6:
            if abs(dI) > 0.05:
                v_curr += 0.55 if dI > 0 else -0.55
        else:
            err = (dI / dV) + (i_new / v_curr)
            if abs(err) > 0.025:
                v_curr += 0.55 if err > 0 else -0.55
        v_curr = np.clip(v_curr, 15.0, 36.0)
        v_ic[k] = v_curr
        _, p_ic[k] = eval_iv(v_curr, k)

    fig, ax = plt.subplots(figsize=(5.6, 3.6))
    steps = np.arange(n_steps)
    ax.plot(steps, p_true, color=T_DARK, lw=1.5, ls="--", label="True $P_{\\mathrm{mpp}}(t)$")
    ax.plot(steps, p_po, color=T_ORANGE, lw=1.9, label="Perturb & Observe (oscillates around MPP)")
    ax.plot(steps, p_ic, color=T_TEAL, lw=2.0, label="Incremental Conductance (settles at MPP)")
    ax.axvline(25, color=T_GRAY, lw=0.9, ls=":")
    ax.text(25.8, 260, r"Irradiance step $600 \to 1000\,\mathrm{W/m}^2$", fontsize=7.8, color=T_GRAY)
    ax.set_xlim(0, 59)
    ax.set_ylim(210, 425)
    ax.set_xlabel("Control Iteration $k$")
    ax.set_ylabel("Harvested PV Power $P$ (W)")
    ax.set_title("MPPT Tracking Dynamics: P&O vs. Incremental Conductance")
    ax.legend(loc="lower right", fontsize=7.6)
    fig.tight_layout()
    save_fig(fig, "pv_mppt_algos")


# ---------------------------------------------------------------------------
# 7. Bidirectional DC-DC Battery CC-CV Control Response
# ---------------------------------------------------------------------------
def make_battery_cc_cv_control() -> None:
    """Simulate a closed-loop bidirectional DC-DC charger transitioning CC -> CV -> Discharge."""
    dt = 1e-3
    T_end = 10.0
    n = int(T_end / dt)
    t = np.arange(n) * dt

    # 48 V Li-ion equivalent circuit (compressed Ah for visual demonstration)
    V_ocv = 51.8
    R_int = 0.08
    C_pack = 140.0  # compressed effective capacitance (F) so CC->CV completes in ~4 s
    V_cv_max = 54.0
    I_cc_max = 20.0

    v_bat = np.zeros(n)
    i_bat = np.zeros(n)
    v_oc = V_ocv
    i_meas = 0.0
    int_v = I_cc_max
    kp_v, ki_v = 15.0, 20.0

    for k in range(n):
        if t[k] < 6.0:
            # Charging phase with CC-CV outer min-selector
            err_v = V_cv_max - v_oc - R_int * i_meas
            int_v_cand = int_v + ki_v * err_v * dt
            i_cv_raw = kp_v * err_v + int_v_cand
            if i_cv_raw >= I_cc_max:
                i_ref = I_cc_max  # CC active; bumpless anti-windup tracking
                int_v = I_cc_max - kp_v * err_v
            else:
                int_v = int_v_cand
                i_ref = max(0.0, i_cv_raw)  # CV active
        else:
            # Load step: switch seamlessly to discharging at -15 A
            i_ref = -15.0

        # Fast inner current loop (~50 ms closed-loop tau)
        i_meas += (i_ref - i_meas) * (dt / 0.05)
        v_oc += (i_meas / C_pack) * dt
        v_term = v_oc + R_int * i_meas

        i_bat[k] = i_meas
        v_bat[k] = v_term

    fig, axes = plt.subplots(2, 1, figsize=(5.8, 3.8), sharex=True)

    # Regions shading
    cv_start = t[np.argmax(i_bat < I_cc_max - 0.3)] if np.any((t > 0.5) & (t < 6.0) & (i_bat < I_cc_max - 0.3)) else 3.2
    for ax in axes:
        ax.axvspan(0, cv_start, color=T_TEAL_L, alpha=0.11)
        ax.axvspan(cv_start, 6.0, color=T_ORANGE, alpha=0.10)
        ax.axvspan(6.0, 10.0, color=T_RED, alpha=0.08)

    axes[0].plot(t, i_bat, color=T_TEAL, lw=2.2, label=r"Battery current $i_{\mathrm{bat}}(t)$")
    axes[0].axhline(I_cc_max, color=T_GRAY, lw=1.0, ls="--", label=r"$I_{\mathrm{cc},\max} = +20\,\mathrm{A}$")
    axes[0].axhline(0.0, color=T_DARK, lw=0.7)
    axes[0].set_ylabel("Current (A)")
    axes[0].set_ylim(-19, 25)
    axes[0].set_title("Bidirectional Battery DC–DC: Closed-Loop CC–CV & Discharge Step")
    axes[0].legend(loc="upper right", fontsize=7.6)
    axes[0].text(cv_start * 0.5, 11.0, "CC Mode\n($i^*$ clamped)", ha="center", fontsize=7.8, color=T_TEAL, fontweight="bold")
    axes[0].text(0.5 * (cv_start + 6.0), 11.0, "CV Mode\n(taper $i$)", ha="center", fontsize=7.8, color="#C2410C", fontweight="bold")
    axes[0].text(8.0, -7.5, "Discharge\n($-15$ A step)", ha="center", fontsize=7.8, color=T_RED, fontweight="bold")

    axes[1].plot(t, v_bat, color=T_ORANGE, lw=2.2, label=r"Terminal voltage $v_{\mathrm{bat}}(t)$")
    axes[1].axhline(V_cv_max, color=T_RED, lw=1.1, ls="--", label=r"$V_{\mathrm{cv},\max} = 54.0\,\mathrm{V}$")
    axes[1].set_xlabel("Time (s)")
    axes[1].set_ylabel("Voltage (V)")
    axes[1].set_xlim(0, 10)
    axes[1].set_ylim(50.5, 55.0)
    axes[1].legend(loc="lower left", fontsize=7.6)

    fig.tight_layout()
    save_fig(fig, "battery_cc_cv_control")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    setup_style()

    generators = [
        ("switch_losses", make_switch_losses),
        ("semiconductor_map", make_semiconductor_map),
        ("rectifiers_1ph", make_rectifiers_1ph),
        ("rectifier_3ph_6pulse", make_rectifier_3ph),
        ("dcdc_pwm_waveforms", make_dcdc_pwm_waveforms),
        ("pv_mppt_impedance & algos", make_pv_mppt_figures),
        ("battery_cc_cv_control", make_battery_cc_cv_control),
    ]

    for label, fn in generators:
        print(f"Generating {label}...")
        fn()

    pdfs = sorted(OUT_DIR.glob("*.pdf"))
    print(f"Done: {len(pdfs)} PDFs written to {OUT_DIR}")


if __name__ == "__main__":
    main()
