"""
ELEN0445 Module 2 Companion Simulation:
1. Closed-loop bidirectional DC-DC battery charger (CC -> CV -> Discharge step),
   companion to Lecture 5 (slides/5_dcdc_rectifiers_and_chargers).
2. Parallel Grid-Forming (GFM) P-f droop sharing with first-order power filter (VSM
   equivalence), reproducing the worked example in Lecture 7
   (slides/7_gfm_coordination_and_transitions).

Generates examples/mod2_dcdc_and_droop_demo.png and verifies steady-state sharing.
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt


def simulate_dcdc_cc_cv() -> tuple[np.ndarray, np.ndarray, np.ndarray, float, float]:
    """Simulate a bidirectional DC-DC charger with CC-CV outer clamping + load step."""
    dt = 1e-3
    t_end = 10.0
    n = int(t_end / dt)
    t = np.arange(n) * dt

    # 48 V Li-ion equivalent circuit (scaled effective capacitance for 10 s demo)
    v_oc = 51.8
    r_int = 0.08
    c_pack = 140.0
    v_cv_max = 54.0
    i_cc_max = 20.0

    i_bat = np.zeros(n)
    v_bat = np.zeros(n)
    i_meas = 0.0
    int_v = i_cc_max
    kp_v, ki_v = 15.0, 20.0

    for k in range(n):
        if t[k] < 6.0:
            err_v = v_cv_max - (v_oc + r_int * i_meas)
            int_v_cand = int_v + ki_v * err_v * dt
            i_cv_raw = kp_v * err_v + int_v_cand
            if i_cv_raw >= i_cc_max:
                i_ref = i_cc_max  # CC active; bumpless anti-windup tracking
                int_v = i_cc_max - kp_v * err_v
            else:
                int_v = int_v_cand
                i_ref = max(0.0, i_cv_raw)  # CV active
        else:
            # Load step: switch seamlessly to discharging at -15 A
            i_ref = -15.0

        # Fast inner current loop (tau_i = 50 ms)
        i_meas += (i_ref - i_meas) * (dt / 0.05)
        v_oc += (i_meas / c_pack) * dt
        v_term = v_oc + r_int * i_meas

        i_bat[k] = i_meas
        v_bat[k] = v_term

    return t, i_bat, v_bat, i_cc_max, v_cv_max


def simulate_parallel_gfm_droop() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Simulate two parallel GFM inverters sharing a step load via P-f droop."""
    dt = 1e-3
    t_end = 3.0
    n = int(t_end / dt)
    t = np.arange(n) * dt

    # Lecture 7 worked example ratings
    p_nom1, p_nom2 = 20_000.0, 10_000.0
    df_max = 0.5
    f0 = 50.0
    mp1 = df_max / p_nom1
    mp2 = df_max / p_nom2

    # Synchronizing stiffness across output impedances (tightly coupled AC bus)
    k_sync1 = 4500.0 * 2.0 * np.pi  # W/rad equiv
    k_sync2 = 2250.0 * 2.0 * np.pi
    tau_f = 0.05  # Low-pass power filter (equivalent to VSM inertia 2H = tau_f / mp)

    p_load = np.where(t < 1.0, 6_000.0, 15_000.0)
    p1 = np.zeros(n)
    p2 = np.zeros(n)
    f1 = np.zeros(n)
    f2 = np.zeros(n)

    p1_f, p2_f = 4_000.0, 2_000.0
    delta1 = 4_000.0 / k_sync1
    delta2 = 2_000.0 / k_sync2

    for k in range(n):
        # Filtered active power measurements -> droop frequency commands
        fi1 = f0 - mp1 * p1_f
        fi2 = f0 - mp2 * p2_f
        f1[k] = fi1
        f2[k] = fi2

        # Common AC bus frequency enforces P1(delta1) + P2(delta2) = P_load
        # Using linearized power-angle coupling: P_i = K_i * (delta_i - theta_bus)
        theta_bus = (k_sync1 * delta1 + k_sync2 * delta2 - p_load[k]) / (k_sync1 + k_sync2)
        p1_inst = k_sync1 * (delta1 - theta_bus)
        p2_inst = k_sync2 * (delta2 - theta_bus)
        p1[k] = p1_inst
        p2[k] = p2_inst

        # Integrate angles relative to 50 Hz frame & update power filters
        delta1 += 2.0 * np.pi * (fi1 - f0) * dt
        delta2 += 2.0 * np.pi * (fi2 - f0) * dt
        p1_f += (p1_inst - p1_f) * (dt / tau_f)
        p2_f += (p2_inst - p2_f) * (dt / tau_f)

    return t, p_load, p1, p2, 0.5 * (f1 + f2)


def main() -> None:
    t_dc, i_bat, v_bat, i_cc_max, v_cv_max = simulate_dcdc_cc_cv()
    t_ac, p_load, p1, p2, f_sys = simulate_parallel_gfm_droop()

    p1_final_kw = p1[-1] / 1000.0
    p2_final_kw = p2[-1] / 1000.0
    f_final_hz = f_sys[-1]

    print(
        f"DC-DC Charger Peak V={np.max(v_bat):.2f} V (limit {v_cv_max:.1f} V) | "
        f"Final i_bat={i_bat[-1]:.2f} A"
    )
    print(
        f"Parallel GFM Droop (15 kW load): P1={p1_final_kw:.2f} kW, "
        f"P2={p2_final_kw:.2f} kW, f_sys={f_final_hz:.3f} Hz"
    )

    assert abs(np.max(v_bat) - v_cv_max) < 0.05, "CV overshoot exceeded 50 mV"
    assert abs(p1_final_kw - 10.0) < 0.05, f"Expected P1=10.0 kW, got {p1_final_kw:.2f}"
    assert abs(p2_final_kw - 5.0) < 0.05, f"Expected P2=5.0 kW, got {p2_final_kw:.2f}"
    assert abs(f_final_hz - 49.75) < 0.005, f"Expected f=49.75 Hz, got {f_final_hz:.3f}"

    fig, axes = plt.subplots(2, 1, figsize=(8.5, 6.2))

    # Panel A: Bidirectional DC-DC CC-CV
    ax1 = axes[0]
    ax1_v = ax1.twinx()
    l1, = ax1.plot(t_dc, i_bat, color="#00707F", lw=2.2, label=r"Battery current $i_{\mathrm{bat}}$ (A)")
    l2, = ax1_v.plot(t_dc, v_bat, color="#F07F3C", lw=2.0, ls="--", label=r"Terminal voltage $v_{\mathrm{bat}}$ (V)")
    ax1.axhline(i_cc_max, color="#6B7280", lw=0.9, ls=":")
    ax1_v.axhline(v_cv_max, color="#D12239", lw=1.0, ls=":")
    ax1.axvline(6.0, color="#232931", lw=1.0, ls="--")
    ax1.text(1.5, 13.0, "CC Charge", color="#00707F", fontweight="bold", fontsize=8.5)
    ax1.text(4.0, 13.0, "CV Taper", color="#C2410C", fontweight="bold", fontsize=8.5)
    ax1.text(7.2, -9.0, "Load Step: Discharge (-15 A)", color="#D12239", fontweight="bold", fontsize=8.5)
    ax1.set_title("1. Bidirectional Battery DC–DC Charger: Closed-Loop CC–CV & Discharge Step")
    ax1.set_xlabel("Time (s)")
    ax1.set_ylabel("Current (A)", color="#00707F")
    ax1_v.set_ylabel("Voltage (V)", color="#F07F3C")
    ax1.set_xlim(0, 10)
    ax1.set_ylim(-18, 24)
    ax1_v.set_ylim(50.5, 55.0)
    ax1.grid(True, alpha=0.25)
    ax1.legend([l1, l2], [l1.get_label(), l2.get_label()], loc="upper right", fontsize=8.5)

    # Panel B: Parallel GFM Droop Sharing
    ax2 = axes[1]
    ax2_f = ax2.twinx()
    lp1, = ax2.plot(t_ac, p1 / 1000.0, color="#00707F", lw=2.2, label=r"Unit 1 (20 kW rated) $P_1$")
    lp2, = ax2.plot(t_ac, p2 / 1000.0, color="#F07F3C", lw=2.0, label=r"Unit 2 (10 kW rated) $P_2$")
    lpl, = ax2.plot(t_ac, p_load / 1000.0, color="#232931", lw=1.3, ls=":", label="Total Load")
    lf, = ax2_f.plot(t_ac, f_sys, color="#D12239", lw=1.8, ls="--", label=r"Bus Frequency $f_{\mathrm{sys}}$ (Hz)")
    ax2.set_title(r"2. Parallel GFM $P\text{--}f$ Droop Sharing ($6 \to 15$ kW Load Step at $t=1.0$ s)")
    ax2.set_xlabel("Time (s)")
    ax2.set_ylabel("Active Power (kW)", color="#00707F")
    ax2_f.set_ylabel("Frequency (Hz)", color="#D12239")
    ax2.set_xlim(0, 3.0)
    ax2.set_ylim(0, 17.5)
    ax2_f.set_ylim(49.65, 50.05)
    ax2.grid(True, alpha=0.25)
    ax2.legend([lp1, lp2, lpl, lf], [lp1.get_label(), lp2.get_label(), lpl.get_label(), lf.get_label()],
               loc="center right", fontsize=8.2)

    fig.tight_layout()
    out_path = Path(__file__).resolve().with_suffix(".png")
    fig.savefig(out_path, dpi=200)
    plt.close(fig)
    print(f"Saved plot to {out_path}")


if __name__ == "__main__":
    main()
