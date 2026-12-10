"""Standardized Matplotlib visualizations for ELEN0445 Module 3."""

from __future__ import annotations

from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt

from .models import SimulationResult


def plot_dispatch(result: SimulationResult, save_path: str | Path | None = None, title: str | None = None) -> None:
    """Plot power balance dispatch stack and SoC / temperature trajectories."""
    df = result.records_df
    hours = np.arange(len(df)) * result.config.dt_hours

    has_hp = result.config.heat_pump.enabled
    n_rows = 3 if has_hp else 2
    fig, axes = plt.subplots(n_rows, 1, figsize=(12, 3.3 * n_rows), sharex=True)

    # Panel 1: Power balance
    ax = axes[0]
    ax.plot(hours, df["load_kw"], "k-", lw=1.6, label="Base Load [kW]")
    ax.plot(hours, df["pv_max_kw"], "gold", ls="--", lw=1.2, label="PV Available [kW]")
    ax.plot(hours, df["p_pv_kw"], "orange", lw=1.4, label="PV Used [kW]")
    ax.plot(hours, df["p_bat_net_kw"], "tab:blue", lw=1.4, label="Battery (+dis/-chg) [kW]")
    if df["p_gen_kw"].abs().max() > 1e-4:
        ax.plot(hours, df["p_gen_kw"], "tab:red", lw=1.4, label="Genset [kW]")
    if df["p_imp_kw"].abs().max() > 1e-4 or df["p_exp_kw"].abs().max() > 1e-4:
        ax.plot(hours, df["p_imp_kw"] - df["p_exp_kw"], "tab:purple", lw=1.3, label="Grid (+imp/-exp) [kW]")
    if df["p_ev_charge_kw"].abs().max() > 1e-4:
        ax.plot(hours, df["p_ev_charge_kw"], "tab:green", ls="-.", lw=1.2, label="EV Charge [kW]")
    if df["p_flex_kw"].abs().max() > 1e-4:
        ax.plot(hours, df["p_flex_kw"], "tab:cyan", ls="-.", lw=1.2, label="Shiftable Load [kW]")
    ax.set_ylabel("Power [kW]")
    ax.set_title(title or f"Microgrid Dispatch — {result.controller_name}")
    ax.grid(True, alpha=0.3)
    ax.legend(loc="upper right", ncol=3, fontsize=8)

    # Panel 2: Battery & EV SoC
    ax = axes[1]
    c_bat = max(result.config.battery.c_bat_kwh, 1e-9)
    ax.plot(hours, 100.0 * df["soc_bat_next_kwh"] / c_bat, "tab:blue", lw=1.8, label="Battery SoC [%]")
    ax.axhline(100.0 * result.config.battery.soc_min_frac, color="gray", ls=":", lw=1.0)
    ax.axhline(100.0 * result.config.battery.soc_max_frac, color="gray", ls=":", lw=1.0)
    if result.config.ev.enabled:
        c_ev = max(result.config.ev.c_ev_kwh, 1e-9)
        ax.plot(hours, 100.0 * df["soc_ev_kwh"] / c_ev, "tab:green", lw=1.4, label="EV SoC [%]")
    ax.set_ylabel("SoC [%]")
    ax.set_ylim(0, 105)
    ax.grid(True, alpha=0.3)
    ax.legend(loc="upper right", fontsize=8)

    if has_hp:
        ax = axes[2]
        ax.plot(hours, df["t_indoor_c"], "tab:red", lw=1.6, label="Indoor Temp $T$ [°C]")
        ax.plot(hours, df["t_set_c"], "k--", lw=1.1, label="Setpoint $T_{\\mathrm{set}}$ [°C]")
        d_t = result.config.heat_pump.delta_t_max_c
        ax.fill_between(hours, df["t_set_c"] - d_t, df["t_set_c"] + d_t, color="green", alpha=0.12, label="Comfort Band")
        ax.set_ylabel("Temperature [°C]")
        ax.grid(True, alpha=0.3)
        ax.legend(loc="upper right", fontsize=8)

    axes[-1].set_xlabel("Simulation Time [hours]")
    plt.tight_layout()
    if save_path is not None:
        Path(save_path).parent.mkdir(parents=True, exist_ok=True)
        plt.savefig(save_path, dpi=150)
        plt.close(fig)
    else:
        plt.show()
