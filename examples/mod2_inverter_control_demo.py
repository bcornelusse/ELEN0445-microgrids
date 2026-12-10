"""
Module 2 Companion Demo: Inverter Control, Synchronization & Microgrid Transitions
==================================================================================

Illustrates four core dynamic control mechanisms from Lectures 5 & 6:
1. Clarke/Park (abc -> dq0) transform and SRF-PLL tracking a +0.5 Hz frequency step.
2. Grid-Following (GFL) decoupled dq inner current loop step response (pole-zero tuned PI).
3. Grid-Forming (GFM) frequency-shifting P/f curtailment (50.2 -> 52.7 Hz, Typhoon-HIL Lab).
4. Four-state Synchrocheck active phase alignment (50.1 Hz slip catching 50.0 Hz grid).

Outputs: examples/mod2_inverter_control_demo.png
"""

from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt


def clarke_park(v_abc: np.ndarray, theta: float) -> np.ndarray:
    """Amplitude-invariant Clarke + Park transformation abc -> dq0."""
    t_p = (2.0 / 3.0) * np.array([
        [np.cos(theta), np.cos(theta - 2 * np.pi / 3), np.cos(theta + 2 * np.pi / 3)],
        [-np.sin(theta), -np.sin(theta - 2 * np.pi / 3), -np.sin(theta + 2 * np.pi / 3)],
        [0.5, 0.5, 0.5],
    ])
    return t_p @ v_abc


def simulate_srf_pll(dt: float = 1e-4, t_end: float = 0.25) -> dict:
    """Simulate 3-phase SRF-PLL tracking a +0.5 Hz frequency step at t=0.05 s."""
    t = np.arange(0, t_end, dt)
    v_peak = 230.0 * np.sqrt(2.0)
    w0 = 2.0 * np.pi * 50.0

    # Target bandwidth fn=25 Hz, damping zeta=0.707
    wn = 2.0 * np.pi * 25.0
    zeta = 0.707
    kp = 2.0 * zeta * wn / v_peak
    ki = (wn ** 2) / v_peak

    theta_true = 0.0
    theta_hat = -0.35  # initial phase offset
    integ = 0.0

    f_true_hist = np.zeros_like(t)
    f_hat_hist = np.zeros_like(t)
    vq_hist = np.zeros_like(t)

    for k, tk in enumerate(t):
        f_true = 50.0 if tk < 0.05 else 50.5
        w_true = 2.0 * np.pi * f_true
        v_abc = v_peak * np.array([
            np.cos(theta_true),
            np.cos(theta_true - 2 * np.pi / 3),
            np.cos(theta_true + 2 * np.pi / 3),
        ])
        _, v_q, _ = clarke_park(v_abc, theta_hat)
        integ += ki * v_q * dt
        w_hat = w0 + kp * v_q + integ

        f_true_hist[k] = f_true
        f_hat_hist[k] = w_hat / (2.0 * np.pi)
        vq_hist[k] = v_q

        theta_true += w_true * dt
        theta_hat += w_hat * dt

    return {"t": t, "f_true": f_true_hist, "f_hat": f_hat_hist, "vq": vq_hist}


def simulate_gfl_current_loop(dt: float = 5e-5, t_end: float = 0.02) -> dict:
    """Simulate decoupled dq PI current loop with pole-zero cancellation."""
    t = np.arange(0, t_end, dt)
    L = 2.0e-3
    R = 0.1
    omega = 2.0 * np.pi * 50.0
    tau_i = 1.0e-3
    kp = L / tau_i
    ki = R / tau_i

    vd = 230.0 * np.sqrt(2.0)
    vq = 0.0

    id_val, iq_val = 0.0, 0.0
    int_d, int_q = 0.0, 0.0

    id_ref = np.where(t >= 0.002, 15.0, 0.0)
    iq_ref = np.where(t >= 0.010, -6.0, 0.0)
    id_hist = np.zeros_like(t)
    iq_hist = np.zeros_like(t)

    for k in range(len(t)):
        err_d = id_ref[k] - id_val
        err_q = iq_ref[k] - iq_val
        int_d += err_d * dt
        int_q += err_q * dt
        ud = kp * err_d + ki * int_d
        uq = kp * err_q + ki * int_q

        # Decoupling + feedforward
        ed = ud - omega * L * iq_val + vd
        eq = uq + omega * L * id_val + vq

        # True coupled RL plant
        did = (ed - vd - R * id_val + omega * L * iq_val) / L
        diq = (eq - vq - R * iq_val - omega * L * id_val) / L
        id_val += did * dt
        iq_val += diq * dt
        id_hist[k] = id_val
        iq_hist[k] = iq_val

    return {"t": t * 1e3, "id_ref": id_ref, "id": id_hist, "iq_ref": iq_ref, "iq": iq_hist}


def simulate_freq_shifting() -> dict:
    """P/f frequency-shifting PV curtailment curve (Typhoon-HIL Lab Sec. 3.1)."""
    f = np.linspace(49.8, 53.0, 400)
    f_start, f_stop = 50.2, 52.7
    p_max = 800.0  # W (Sunny Boy 800 VA)
    p_pv = np.where(
        f <= f_start,
        p_max,
        np.where(f < f_stop, p_max * (1.0 - (f - f_start) / (f_stop - f_start)), 0.0),
    )
    return {"f": f, "p_pv": p_pv}


def simulate_synchrocheck(dt: float = 1e-3, t_end: float = 6.0) -> dict:
    """Simulate 4-state active phase alignment with 50.1 Hz slip catching 50.0 Hz grid."""
    t = np.arange(0, t_end, dt)
    f_grid = 50.0
    theta_grid = 0.0
    theta_inv = -np.deg2rad(140.0)  # initial 140 deg lag

    phase_err_deg = np.zeros_like(t)
    f_inv_hist = np.zeros_like(t)
    synchro_ok = np.zeros_like(t)
    sync_timer = 0.0
    t_sync_req = 0.5  # 500 ms hold requirement
    closed = False

    for k, tk in enumerate(t):
        dtheta = (theta_grid - theta_inv + np.pi) % (2 * np.pi) - np.pi
        err_deg = np.rad2deg(dtheta)

        if closed:
            f_inv = f_grid
            theta_inv = theta_grid
            synchro_ok[k] = 1.0
        else:
            # State 2: Active phase matching (slip 50.15 Hz until within 3 deg, then match)
            if abs(err_deg) > 2.5 and tk >= 0.5:
                f_inv = 50.15 if err_deg > 0 else 49.85
            elif tk >= 0.5:
                f_inv = f_grid + 0.05 * (dtheta / np.deg2rad(10.0))
            else:
                f_inv = f_grid  # State 1: Grid detection

            if abs(err_deg) < 10.0 and abs(f_inv - f_grid) < 0.1 and tk >= 0.5:
                sync_timer += dt
                if sync_timer >= t_sync_req:
                    synchro_ok[k] = 1.0
                    closed = True
            else:
                sync_timer = 0.0

        phase_err_deg[k] = err_deg
        f_inv_hist[k] = f_inv
        theta_grid += 2.0 * np.pi * f_grid * dt
        theta_inv += 2.0 * np.pi * f_inv * dt

    return {"t": t, "err_deg": phase_err_deg, "f_inv": f_inv_hist, "synchro_ok": synchro_ok}


def main() -> None:
    pll = simulate_srf_pll()
    gfl = simulate_gfl_current_loop()
    pf = simulate_freq_shifting()
    sync = simulate_synchrocheck()

    fig, axes = plt.subplots(2, 2, figsize=(12, 8))

    # 1. SRF-PLL
    ax = axes[0, 0]
    ax.plot(pll["t"] * 1e3, pll["f_true"], "k--", label="Grid frequency $f_{\\mathrm{grid}}$")
    ax.plot(pll["t"] * 1e3, pll["f_hat"], "tab:blue", lw=1.8, label="SRF-PLL estimate $\\hat{f}$")
    ax.set_title("1. SRF-PLL Tracking (+0.5 Hz Step at 50 ms)")
    ax.set_xlabel("Time [ms]")
    ax.set_ylabel("Frequency [Hz]")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)

    # 2. GFL decoupled dq current control
    ax = axes[0, 1]
    ax.step(gfl["t"], gfl["id_ref"], "k--", where="post", label="$I_d^*$ (Active)")
    ax.plot(gfl["t"], gfl["id"], color="teal", lw=1.8, label="$I_d$ measured")
    ax.step(gfl["t"], gfl["iq_ref"], "r--", where="post", label="$I_q^*$ (Reactive)")
    ax.plot(gfl["t"], gfl["iq"], "tab:orange", lw=1.8, label="$I_q$ measured")
    ax.set_title("2. GFL Decoupled $dq$ Current Control ($\\tau_i = 1$ ms)")
    ax.set_xlabel("Time [ms]")
    ax.set_ylabel("Current [A]")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)

    # 3. GFM P/f frequency shifting
    ax = axes[1, 0]
    ax.plot(pf["f"], pf["p_pv"], "tab:orange", lw=2.2)
    ax.axvline(50.2, color="gray", ls="--", lw=1.0, label="$f_{\\mathrm{start}}=50.2$ Hz")
    ax.axvline(52.7, color="red", ls="--", lw=1.0, label="$f_{\\mathrm{stop}}=52.7$ Hz")
    ax.set_title("3. Islanded Frequency-Shifting PV Curtailment (B37)")
    ax.set_xlabel("AC Bus Frequency [Hz]")
    ax.set_ylabel("PV Power Limit $P_{\\mathrm{pv}}$ [W]")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)

    # 4. Synchrocheck 4-state active alignment
    ax = axes[1, 1]
    ax.plot(sync["t"], sync["err_deg"], "tab:purple", lw=1.8, label="Phase error $\\Delta\\theta$ [deg]")
    ax.axhspan(-10, 10, color="green", alpha=0.12, label="$|\\Delta\\theta| < 10^\\circ$ window")
    t_close = sync["t"][np.argmax(sync["synchro_ok"] > 0.5)]
    ax.axvline(t_close, color="tab:green", ls="-.", lw=1.5, label=f"Contactor close ({t_close:.2f} s)")
    ax.set_title("4. Synchrocheck Active Phase Alignment & Hold ($T_{\\mathrm{sync}}=0.5$ s)")
    ax.set_xlabel("Time [s]")
    ax.set_ylabel("Phase Error [deg]")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)

    plt.tight_layout()
    out_path = Path(__file__).resolve().parent / "mod2_inverter_control_demo.png"
    plt.savefig(out_path, dpi=150)
    plt.close(fig)
    print(f"Saved Module 2 control demo figure to {out_path}")
    print(f"Final PLL freq: {pll['f_hat'][-1]:.3f} Hz | Synchrocheck closed at t={t_close:.2f} s")


if __name__ == "__main__":
    main()
