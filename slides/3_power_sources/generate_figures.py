"""
Generate crisp vector PDF figures for ELEN0445 Lecture 3:
"Distributed Power Generation Sources"

All figures use the ULiège / trigon Beamer color palette and are saved in
slides/3_power_sources/images/generated/.
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
from scipy import optimize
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
# 1. Wind Turbine Cp(lambda, beta) vs Tip-Speed Ratio
# ---------------------------------------------------------------------------
def make_wind_cp_tsr() -> None:
    lam = np.linspace(0.2, 13.5, 500)

    def cp_3blade(lmb, beta_deg):
        inv_li = 1.0 / (lmb + 0.08 * beta_deg) - 0.035 / (beta_deg**3 + 1.0)
        cp = 0.5176 * (116.0 * inv_li - 0.4 * beta_deg - 5.0) * np.exp(-21.0 * inv_li) + 0.0068 * lmb
        return np.maximum(0.0, cp)

    # Ideal rotor with wake rotation (Glauert approximation)
    cp_ideal_wake = (16.0 / 27.0) * (lam**2 / (lam**2 + 0.45))

    # Other classic rotor types (smooth parametric representations)
    cp_darrieus = 0.36 * np.exp(-((lam - 4.6) / 1.8) ** 2) * (lam > 1.5)
    cp_multiblade = 0.30 * np.exp(-((lam - 1.1) / 0.75) ** 2)
    cp_savonius = 0.17 * np.exp(-((lam - 0.85) / 0.55) ** 2)

    fig, ax = plt.subplots(figsize=(6.6, 3.8))
    ax.axhline(16.0 / 27.0, color=T_DARK, lw=1.4, ls="--", label="Betz limit ($16/27 \\approx 59.3\\%$)")
    ax.plot(lam, cp_ideal_wake, color=T_GRAY, lw=1.4, ls="-.", label="Ideal rotor (with wake rotation)")

    for beta, col, lw in [(0, T_TEAL, 2.5), (5, T_TEAL_L, 1.8), (10, T_ORANGE, 1.8), (15, T_RED, 1.6)]:
        cp_b = cp_3blade(lam, beta)
        ax.plot(lam, cp_b, color=col, lw=lw, label=rf"3-blade HAWT ($\beta={beta}^\circ$)")

    ax.plot(lam, cp_darrieus, color=T_AMBER, lw=1.5, ls=":", label="Darrieus (VAWT)")
    ax.plot(lam, cp_multiblade, color="#7C3AED", lw=1.4, ls=":", label="Multi-blade")
    ax.plot(lam, cp_savonius, color="#9CA3AF", lw=1.4, ls=":", label="Savonius")

    # Mark optimum TSR
    cp0 = cp_3blade(lam, 0)
    idx_opt = np.argmax(cp0)
    ax.scatter([lam[idx_opt]], [cp0[idx_opt]], color=T_TEAL, s=45, zorder=5)
    ax.annotate(rf"$\lambda_{{\mathrm{{opt}}}} \approx {lam[idx_opt]:.1f},\ C_{{p,\max}} \approx {cp0[idx_opt]:.2f}$",
                xy=(lam[idx_opt], cp0[idx_opt]), xytext=(1.5, 0.46),
                arrowprops=dict(arrowstyle="->", color=T_TEAL, lw=1.0),
                fontsize=7.8, color=T_TEAL, fontweight="bold")

    ax.set_xlim(0, 13.5)
    ax.set_ylim(0, 0.72)
    ax.set_xlabel(r"Tip-Speed Ratio $\lambda = \frac{\omega_r R}{v}$")
    ax.set_ylabel(r"Power Coefficient $C_p(\lambda, \beta)$")
    ax.set_title(r"Rotor Aerodynamic Efficiency $C_p$ vs. Tip-Speed Ratio & Pitch Angle $\beta$")
    ax.legend(loc="upper right", ncol=2, fontsize=6.8)
    fig.tight_layout()
    save_fig(fig, "wind_cp_tsr")


# ---------------------------------------------------------------------------
# 10. Wind Turbine 4-Region Power Curve
# ---------------------------------------------------------------------------
def make_wind_power_curve() -> None:
    v = np.linspace(0, 28, 800)
    v_ci, v_rat, v_co = 3.5, 12.0, 25.0
    p_pu = np.zeros_like(v)
    mask_2 = (v >= v_ci) & (v < v_rat)
    # Smooth cubic ramp between cut-in and rated
    p_pu[mask_2] = (v[mask_2]**3 - v_ci**3) / (v_rat**3 - v_ci**3)
    mask_3 = (v >= v_rat) & (v <= v_co)
    p_pu[mask_3] = 1.0

    # Rotor speed curve (norm)
    w_pu = np.zeros_like(v)
    w_pu[(v >= v_ci) & (v < v_rat)] = 0.45 + 0.55 * (v[(v >= v_ci) & (v < v_rat)] - v_ci) / (v_rat - v_ci)
    w_pu[mask_3] = 1.0

    fig, ax = plt.subplots(figsize=(7.0, 3.8))
    ax.axvspan(0, v_ci, color="#E5E7EB", alpha=0.5)
    ax.axvspan(v_ci, v_rat, color=T_TEAL_L, alpha=0.12)
    ax.axvspan(v_rat, v_co, color=T_ORANGE, alpha=0.12)
    ax.axvspan(v_co, 28, color=T_RED, alpha=0.10)

    ax.plot(v, p_pu, color=T_TEAL, lw=2.6, label=r"Electrical power $P / P_{\mathrm{rated}}$")
    ax.plot(v, w_pu, color=T_ORANGE, lw=1.7, ls="--", label=r"Rotor speed $\omega_r / \omega_{r,\mathrm{nom}}$")

    ax.text(1.75, 0.90, "Region 1\nBelow\ncut-in", ha="center", fontsize=8, color=T_DARK, fontweight="bold")
    ax.text(7.75, 0.90, "Region 2\nMPPT ($P \\propto v^3$)\nConstant $\\lambda_{\\mathrm{opt}}$", ha="center",
            fontsize=8, color=T_TEAL, fontweight="bold")
    ax.text(18.5, 0.72, "Region 3\nRated Power\nPitch / stall limiting", ha="center",
            fontsize=8, color="#C2410C", fontweight="bold")
    ax.text(26.5, 0.90, "Region 4\nCut-out\nProtection", ha="center", fontsize=8, color=T_RED, fontweight="bold")

    ax.axvline(v_ci, color=T_GRAY, lw=0.9, ls=":")
    ax.axvline(v_rat, color=T_GRAY, lw=0.9, ls=":")
    ax.axvline(v_co, color=T_RED, lw=0.9, ls=":")

    ax.set_xticks([0, 3.5, 8, 12, 16, 20, 25, 28])
    ax.set_xticklabels(["0", "$v_{\\mathrm{ci}}$\n(3.5)", "8", "$v_{\\mathrm{rated}}$\n(12)", "16", "20", "$v_{\\mathrm{co}}$\n(25)", "28"])
    ax.set_xlim(0, 28)
    ax.set_ylim(-0.04, 1.12)
    ax.set_xlabel(r"Wind Speed $v$ (m/s)")
    ax.set_ylabel("Normalized Power & Speed (p.u.)")
    ax.set_title("Variable-Speed Pitch-Regulated Wind Turbine Operating Curve")
    ax.legend(loc="center right", bbox_to_anchor=(0.98, 0.35), fontsize=8)
    fig.tight_layout()
    save_fig(fig, "wind_power_curve")


# ---------------------------------------------------------------------------
# PV 5-Parameter Single-Diode Solver
# ---------------------------------------------------------------------------
def pv_iv_curve(
    G: float = 1000.0,
    T_c: float = 25.0,
    n_cells: int = 60,
    I_sc_stc: float = 13.7,
    V_oc_stc: float = 37.2,
    alpha_i: float = 0.0005,   # 0.05%/K
    beta_v: float = -0.0029,   # -0.29%/K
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

    # Scale photocurrent and Voc with G and T
    I_L = I_sc_stc * (G / 1000.0) * (1.0 + alpha_i * (T_c - 25.0))
    V_oc_est = max(1.0, V_oc_stc * (1.0 + beta_v * (T_c - 25.0)) + Vt * np.log(max(G / 1000.0, 1e-3)))

    # Calibrate I_0 at open circuit at STC first, then scale by T^3 exp(-Eg/kT)
    Vt_stc = n_cells * n_id * k_b * T_stc / q_e
    I_0_stc = (I_sc_stc - V_oc_stc / R_sh) / (np.exp(V_oc_stc / Vt_stc) - 1.0)
    Eg = 1.12 * q_e
    I_0 = I_0_stc * ((T_k / T_stc) ** 3) * np.exp((Eg / (n_id * k_b)) * (1.0 / T_stc - 1.0 / T_k))

    def f_i(I, V):
        arg = np.clip((V + I * R_s) / Vt, -50.0, 80.0)
        return I_L - I_0 * (np.exp(arg) - 1.0) - (V + I * R_s) / R_sh - I

    # Find actual Voc where I=0
    V_oc = optimize.brentq(lambda V: f_i(0.0, V), 0.1, V_oc_est * 1.25)
    V_grid = np.linspace(0.0, V_oc, n_pts)
    I_grid = np.zeros_like(V_grid)
    for idx, V in enumerate(V_grid):
        I_grid[idx] = optimize.brentq(lambda I: f_i(I, V), -0.2, I_L * 1.1 + 0.5)
    I_grid = np.maximum(0.0, I_grid)
    P_grid = V_grid * I_grid
    return V_grid, I_grid, P_grid


# ---------------------------------------------------------------------------
# 11. PV I-V & P-V Across Irradiance & Temperature
# ---------------------------------------------------------------------------
def make_pv_irrad_temp() -> None:
    fig, axes = plt.subplots(1, 2, figsize=(8.8, 3.3))

    # (a) Irradiance sweep
    ax1 = axes[0]
    ax1_p = ax1.twinx()
    ax1_p.spines["top"].set_visible(False)
    irrad_vals = [1000, 800, 600, 400, 200]
    cols = [T_TEAL, T_TEAL_L, T_AMBER, T_ORANGE, T_RED]
    mpp_v, mpp_p = [], []
    for G, col in zip(irrad_vals, cols):
        V, I, P = pv_iv_curve(G=G, T_c=25.0)
        ax1.plot(V, I, color=col, lw=1.9, label=f"{G} W/m$^2$")
        ax1_p.plot(V, P, color=col, lw=1.3, ls="--", alpha=0.8)
        idx = np.argmax(P)
        mpp_v.append(V[idx])
        mpp_p.append(P[idx])
    ax1_p.plot(mpp_v, mpp_p, "o-", color=T_DARK, ms=4.5, lw=1.1, label="MPP locus")
    ax1.set_title("(a) Irradiance Effect ($T_{\\mathrm{cell}} = 25^\\circ\\mathrm{C}$)")
    ax1.set_xlabel("Module Voltage $V$ (V)")
    ax1.set_ylabel("Current $I$ (A)", color=T_TEAL)
    ax1_p.set_ylabel("Power $P$ (W)", color=T_DARK)
    ax1.set_xlim(0, 42)
    ax1.set_ylim(0, 15.5)
    ax1_p.set_ylim(0, 450)
    ax1.legend(loc="center left", fontsize=7.6, title="Solid: $I(V)$, Dashed: $P(V)$", title_fontsize=7.3)

    # (b) Temperature sweep
    ax2 = axes[1]
    ax2_p = ax2.twinx()
    ax2_p.spines["top"].set_visible(False)
    temp_vals = [0, 25, 50, 75]
    cols_t = [T_TEAL, T_TEAL_L, T_ORANGE, T_RED]
    for Tc, col in zip(temp_vals, cols_t):
        V, I, P = pv_iv_curve(G=1000.0, T_c=Tc)
        ax2.plot(V, I, color=col, lw=1.9, label=f"{Tc}$^\\circ$C")
        ax2_p.plot(V, P, color=col, lw=1.3, ls="--", alpha=0.8)
    ax2.annotate("Cold day:\nhigher $V_{\\mathrm{oc}}$\n(inverter limit!)",
                 xy=(39.9, 1.0), xytext=(17.5, 3.0),
                 arrowprops=dict(arrowstyle="->", color=T_TEAL, lw=1.0),
                 fontsize=7.6, color=T_TEAL, fontweight="bold")
    ax2.set_title("(b) Temperature Effect ($G = 1000\\,\\mathrm{W/m}^2$)")
    ax2.set_xlabel("Module Voltage $V$ (V)")
    ax2.set_ylabel("Current $I$ (A)", color=T_TEAL)
    ax2_p.set_ylabel("Power $P$ (W)", color=T_DARK)
    ax2.set_xlim(0, 42)
    ax2.set_ylim(0, 15.5)
    ax2_p.set_ylim(0, 480)
    ax2.legend(loc="lower left", fontsize=7.8)

    fig.tight_layout()
    save_fig(fig, "pv_iv_pv_irrad_temp")


# ---------------------------------------------------------------------------
# 12. PV Partial Shading & Bypass Diodes
# ---------------------------------------------------------------------------
def make_pv_partial_shading() -> None:
    # 3 substrings of 20 cells each (bypass diode forward drop ~ 0.6 V)
    V1, I1, _ = pv_iv_curve(G=1000.0, T_c=25.0, n_cells=20, V_oc_stc=12.4, R_s=0.073, R_sh=116.0)
    V2, I2, _ = pv_iv_curve(G=1000.0, T_c=25.0, n_cells=20, V_oc_stc=12.4, R_s=0.073, R_sh=116.0)
    V3, I3, _ = pv_iv_curve(G=350.0, T_c=25.0, n_cells=20, V_oc_stc=12.4, R_s=0.073, R_sh=116.0)

    # Uniform string
    V_uni = V1 + V2 + V3 * 0 + V1  # 3 identical 1000 W/m^2 substrings
    V_unif, I_unif, P_unif = pv_iv_curve(G=1000.0, T_c=25.0, n_cells=60, V_oc_stc=37.2)

    # For any string current I_s in [0, I_sc_max], substring voltage is V_k(I_s) if I_s <= I_sc_k, else -0.6 V (bypass ON)
    I_sweep = np.linspace(0.0, np.max(I1) * 0.999, 600)

    def v_of_i(V_arr, I_arr, i_val):
        if i_val > I_arr[0]:
            return -0.6
        # I_arr decreases monotonically with V_arr
        return float(np.interp(i_val, I_arr[::-1], V_arr[::-1]))

    V_shad = np.array([
        v_of_i(V1, I1, iv) + v_of_i(V2, I2, iv) + v_of_i(V3, I3, iv)
        for iv in I_sweep
    ])
    mask_pos = V_shad >= 0
    V_shad = V_shad[mask_pos]
    I_shad = I_sweep[mask_pos]
    P_shad = V_shad * I_shad

    # Identify GMPP and LMPP
    mask_left = V_shad < 24.0
    idx_gmpp = np.argmax(P_shad * mask_left)
    mask_right = V_shad > 24.0
    idx_lmpp = np.argmax(P_shad * mask_right)

    fig, axes = plt.subplots(1, 2, figsize=(8.4, 3.15))

    axes[0].plot(V_unif, I_unif, color=T_TEAL, lw=2.2, label="Uniform ($1000\\,\\mathrm{W/m}^2$)")
    axes[0].plot(V_shad, I_shad, color=T_ORANGE, lw=2.2, label="1/3 shaded ($350\\,\\mathrm{W/m}^2$)")
    axes[0].annotate("Bypass diode\nconducts", xy=(20.5, 8.0), xytext=(8.0, 5.2),
                     arrowprops=dict(arrowstyle="->", color=T_ORANGE, lw=1.1),
                     fontsize=8.2, color=T_ORANGE, fontweight="bold")
    axes[0].set_title("(a) $I\\text{--}V$ Characteristic")
    axes[0].set_xlabel("Module Voltage $V$ (V)")
    axes[0].set_ylabel("Current $I$ (A)")
    axes[0].set_xlim(0, 40)
    axes[0].set_ylim(0, 15.5)
    axes[0].legend(loc="lower left", fontsize=8)

    axes[1].plot(V_unif, P_unif, color=T_TEAL, lw=2.2, label="Uniform ($P_{\\max} \\approx 403$ W)")
    axes[1].plot(V_shad, P_shad, color=T_ORANGE, lw=2.2, label="Partial shading (multi-peak)")
    axes[1].scatter([V_shad[idx_gmpp]], [P_shad[idx_gmpp]], color=T_RED, s=55, zorder=5)
    axes[1].scatter([V_shad[idx_lmpp]], [P_shad[idx_lmpp]], color=T_DARK, s=45, zorder=5)
    axes[1].annotate(f"Global MPP\n({P_shad[idx_gmpp]:.0f} W)",
                     xy=(V_shad[idx_gmpp], P_shad[idx_gmpp]),
                     xytext=(V_shad[idx_gmpp] - 8.5, P_shad[idx_gmpp] + 55),
                     arrowprops=dict(arrowstyle="->", color=T_RED, lw=1.1),
                     fontsize=8.2, color=T_RED, fontweight="bold")
    axes[1].annotate(f"Local MPP\n({P_shad[idx_lmpp]:.0f} W)",
                     xy=(V_shad[idx_lmpp], P_shad[idx_lmpp]),
                     xytext=(V_shad[idx_lmpp] - 1.5, P_shad[idx_lmpp] + 90),
                     arrowprops=dict(arrowstyle="->", color=T_DARK, lw=1.1),
                     fontsize=8.2, color=T_DARK, fontweight="bold")
    axes[1].set_title("(b) $P\\text{--}V$ Curve: Local vs. Global MPP")
    axes[1].set_xlabel("Module Voltage $V$ (V)")
    axes[1].set_ylabel("Power $P$ (W)")
    axes[1].set_xlim(0, 40)
    axes[1].set_ylim(0, 440)
    axes[1].legend(loc="upper left", fontsize=8)

    fig.tight_layout()
    save_fig(fig, "pv_partial_shading")


# ---------------------------------------------------------------------------
# 5. PEMFC Polarization & Power Density Curve
# ---------------------------------------------------------------------------
def make_fc_polarization() -> None:
    j = np.linspace(0.005, 1.38, 400)  # A/cm^2
    E_rev = 1.23
    # Activation (Tafel), Ohmic, Concentration (mass transport) losses
    v_act = 0.22 + 0.055 * np.log(j / 0.005)
    v_ohm = 0.24 * j
    v_conc = 0.045 * np.exp(2.0 * (j - 1.05)) * (j > 0.4)
    # Smooth concentration term
    v_conc = 0.025 * (np.exp(2.3 * np.maximum(0.0, j - 0.85)) - 1.0)
    v_cell = np.maximum(0.0, E_rev - v_act - v_ohm - v_conc)
    p_dens = v_cell * j  # W/cm^2

    idx_pk = np.argmax(p_dens)
    idx_nom = np.argmin(np.abs(v_cell - 0.68))

    fig, ax = plt.subplots(figsize=(6.8, 3.8))
    ax_p = ax.twinx()
    ax_p.spines["top"].set_visible(False)

    ax.axvspan(0, 0.18, color=T_TEAL_L, alpha=0.14)
    ax.axvspan(0.18, 0.95, color=T_ORANGE, alpha=0.10)
    ax.axvspan(0.95, 1.40, color=T_RED, alpha=0.12)

    ax.axhline(E_rev, color=T_DARK, lw=1.2, ls="--", label=r"Reversible $E_r = 1.23\,\mathrm{V}$")
    ax.plot(j, v_cell, color=T_TEAL, lw=2.5, label=r"Cell voltage $V_{\mathrm{cell}}(j)$")
    ax_p.plot(j, p_dens, color=T_ORANGE, lw=2.2, ls="-.", label=r"Power density $p = V_{\mathrm{cell}}\,j$")

    ax.scatter([j[idx_nom]], [v_cell[idx_nom]], color=T_TEAL, s=55, zorder=5)
    ax.annotate("Nominal high-eff. point\n($\\approx 0.68$ V, $\\eta \\sim 55\\%$)",
                xy=(j[idx_nom], v_cell[idx_nom]), xytext=(0.38, 0.92),
                arrowprops=dict(arrowstyle="->", color=T_TEAL, lw=1.1),
                fontsize=8, color=T_TEAL, fontweight="bold")

    ax_p.scatter([j[idx_pk]], [p_dens[idx_pk]], color=T_ORANGE, s=55, zorder=5)
    ax.annotate(f"Peak power\n($\\approx {v_cell[idx_pk]:.2f}$ V, {p_dens[idx_pk]:.2f} W/cm$^2$)",
                xy=(j[idx_pk], v_cell[idx_pk]), xytext=(0.62, 0.20),
                arrowprops=dict(arrowstyle="->", color="#C2410C", lw=1.1),
                fontsize=8, color="#C2410C", fontweight="bold")

    ax.text(0.09, 1.08, "Activation\nlosses", ha="center", fontsize=7.4, color=T_TEAL, fontweight="bold")
    ax.text(0.56, 1.08, "Ohmic losses\n($I R_{\\mathrm{mem}}$)", ha="center", fontsize=7.4, color="#C2410C", fontweight="bold")
    ax.text(1.17, 1.08, "Mass-transport\n(concentration)", ha="center", fontsize=7.4, color=T_RED, fontweight="bold")

    ax.set_xlim(0, 1.38)
    ax.set_ylim(0, 1.32)
    ax_p.set_ylim(0, 0.65)
    ax.set_xlabel(r"Current Density $j$ ($\mathrm{A/cm}^2$)")
    ax.set_ylabel(r"Cell Voltage $V_{\mathrm{cell}}$ (V)", color=T_TEAL)
    ax_p.set_ylabel(r"Power Density ($\mathrm{W/cm}^2$)", color="#C2410C")
    ax.set_title("PEM Fuel Cell Polarization & Power Density Characteristic")
    ax.legend(loc="lower left", fontsize=7.8)
    fig.tight_layout()
    save_fig(fig, "fc_polarization")


# ---------------------------------------------------------------------------
# 15. Dispatchable DER Part-Load Efficiency & Linearized Willans Fuel Curve
# ---------------------------------------------------------------------------
def make_dispatchable_efficiency_fuel() -> None:
    load = np.linspace(0.05, 1.0, 200)
    # Realistic electrical efficiency curves
    eta_ice = 41.0 * (load / (0.14 + 0.88 * load + 0.08 * (load**2))) * (1.0 - 0.06 * np.maximum(0, load - 0.85))
    eta_mt = 31.0 * (load / (0.28 + 0.72 * load))
    # PEMFC efficiency peaks at 25-40% partial load (higher cell voltage ~0.72V vs ~0.60V at full)
    eta_fc = 58.0 * (load / (0.04 + 0.96 * load)) * (1.0 - 0.22 * load)

    # Willans fuel curve (normalized to full-load fuel = 1.0)
    p_pu = np.linspace(0.0, 1.0, 200)
    b_nl = 0.14  # no-load intercept
    a_slope = 1.0 - b_nl
    f_linear = a_slope * p_pu + b_nl
    # Actual fuel curve (slightly convex below P_min)
    f_actual = f_linear + 0.05 * ((0.35 - p_pu) / 0.35) ** 2 * (p_pu < 0.35)

    fig, axes = plt.subplots(1, 2, figsize=(8.8, 3.15))

    axes[0].plot(load * 100, eta_fc, color=T_TEAL, lw=2.3, label="PEM Fuel Cell (peaks at part-load)")
    axes[0].plot(load * 100, eta_ice, color=T_ORANGE, lw=2.3, label="Diesel ICE Genset")
    axes[0].plot(load * 100, eta_mt, color=T_DARK, lw=2.0, ls="--", label="Microturbine (electrical)")
    axes[0].axvspan(0, 30, color=T_RED, alpha=0.09)
    axes[0].axvline(30, color=T_RED, lw=1.0, ls=":")
    axes[0].text(15, 6, "Low-load\nICE penalty", ha="center", fontsize=7.5, color=T_RED, fontweight="bold")
    axes[0].set_title("(a) Part-Load Electrical Efficiency")
    axes[0].set_xlabel(r"Load Fraction $P / P_{\mathrm{rated}}$ (%)")
    axes[0].set_ylabel(r"Electrical Efficiency $\eta_{\mathrm{el}}$ (%)")
    axes[0].set_xlim(5, 100)
    axes[0].set_ylim(0, 62)
    axes[0].legend(loc="upper right", fontsize=7.5)

    axes[1].axvspan(0, 35, color=T_RED, alpha=0.10, label=r"Avoid $P < P_{\min}$ (wet stacking / soot)")
    axes[1].plot(p_pu * 100, f_actual, color=T_ORANGE, lw=1.6, ls=":", label="Non-linear genset fuel curve")
    axes[1].plot(p_pu[p_pu >= 0.35] * 100, f_linear[p_pu >= 0.35], color=T_TEAL, lw=2.5,
                 label=r"Module 3 MILP model: $F(P)=aP + bP_{\mathrm{rated}}$")
    axes[1].plot(p_pu[p_pu < 0.35] * 100, f_linear[p_pu < 0.35], color=T_TEAL, lw=1.2, ls="--", alpha=0.6)
    axes[1].scatter([0], [b_nl], color=T_TEAL, s=45, zorder=5)
    axes[1].annotate(f"No-load fuel\n($b \\approx {b_nl:.2f}$)", xy=(0, b_nl), xytext=(4, 0.44),
                     arrowprops=dict(arrowstyle="->", color=T_TEAL, lw=1.0),
                     fontsize=7.6, color=T_TEAL, fontweight="bold")
    axes[1].axvline(35, color=T_RED, lw=1.1, ls="--")
    axes[1].text(37, 0.85, r"$P_{\min} \approx 30\text{--}40\%$", fontsize=8.2, color=T_RED, fontweight="bold")
    axes[1].set_title("(b) Linearized Fuel Curve & Minimum Load")
    axes[1].set_xlabel(r"Output Power $P / P_{\mathrm{rated}}$ (%)")
    axes[1].set_ylabel("Normalized Fuel Flow $F / F_{\\mathrm{rated}}$")
    axes[1].set_xlim(0, 100)
    axes[1].set_ylim(0, 1.08)
    axes[1].legend(loc="lower right", fontsize=7.4)

    fig.tight_layout()
    save_fig(fig, "dispatchable_efficiency_fuel")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    setup_style()

    generators = [
        ("wind_cp_tsr", make_wind_cp_tsr),
        ("wind_power_curve", make_wind_power_curve),
        ("pv_iv_pv_irrad_temp", make_pv_irrad_temp),
        ("pv_partial_shading", make_pv_partial_shading),
        ("fc_polarization", make_fc_polarization),
        ("dispatchable_efficiency_fuel", make_dispatchable_efficiency_fuel),
    ]

    for label, fn in generators:
        print(f"Generating {label}...")
        fn()

    pdfs = sorted(OUT_DIR.glob("*.pdf"))
    print(f"Done: {len(pdfs)} PDFs written to {OUT_DIR}")


if __name__ == "__main__":
    main()
