"""
Stage 1 Reference Solution: Real-Time Optimization & Control (Pyomo + HiGHS)
==========================================================================

Implements and benchmarks four real-time controllers inside MicrogridSimulator:
1. RBCController          : Merit-order Rule-Based Control (PV -> Battery -> Genset -> Slacks).
2. RealtimeLPController   : Pyomo LP Problem (1) without slack variables (exposes overload infeasibility).
3. SlackRealtimeLPController : Pyomo LP Problem (2) with slack variables p^+, p^- >= 0.
4. GridTiedRTController   : Pyomo LP with grid import/export tariffs (illustrates myopic battery dump).

Outputs: module3/solutions/stage1_realtime_comparison.png
"""

from __future__ import annotations

from pathlib import Path
import pandas as pd
import pyomo.environ as pyo
import matplotlib.pyplot as plt

from microgrid_sim import (
    Action,
    BaseController,
    Forecast,
    MicrogridConfig,
    MicrogridSimulator,
    Observation,
    get_highs_solver,
    load_csv,
    solve_pyomo_model,
)


class RBCController(BaseController):
    """Merit-order Rule-Based Controller for off-grid PV + Battery + Genset."""

    name = "RBC"

    def act(self, obs: Observation, forecast: Forecast | None = None) -> Action:
        cfg = self.config
        dt = cfg.dt_hours
        p_pv_max = obs.pv_max_kw
        p_load = obs.load_kw

        max_c = min(
            cfg.battery.p_max_kw,
            max(0.0, (cfg.battery.soc_max_kwh - obs.state.soc_bat_kwh) / (cfg.battery.eta_c * dt)),
        )
        max_d = min(
            cfg.battery.p_max_kw,
            max(0.0, (obs.state.soc_bat_kwh - cfg.battery.soc_min_kwh) * cfg.battery.eta_d / dt),
        )
        p_gen_max = cfg.genset.p_max_kw if cfg.genset.enabled else 0.0

        delta = p_load - p_pv_max
        p_c = 0.0
        p_d = 0.0
        p_gen = 0.0

        if delta <= 0.0:
            # Excess PV charges battery up to max_c; remaining is curtailed
            p_c = min(-delta, max_c)
            p_pv = min(p_pv_max, p_load + p_c)
        else:
            p_pv = p_pv_max
            p_d = min(delta, max_d)
            rem = delta - p_d
            if rem > 0.0:
                p_gen = min(rem, p_gen_max)

        return Action(
            p_pv_kw=p_pv,
            p_bat_charge_kw=p_c,
            p_bat_discharge_kw=p_d,
            p_gen_kw=p_gen,
        )


class RealtimeLPController(BaseController):
    """
    Pyomo LP Problem (1) without slack variables.
    Demonstrates infeasibility when load exceeds PV + battery discharge + genset capacity.
    """

    name = "LP_Prob1 (No Slacks)"

    def act(self, obs: Observation, forecast: Forecast | None = None) -> Action:
        cfg = self.config
        dt = cfg.dt_hours
        max_c = min(
            cfg.battery.p_max_kw,
            max(0.0, (cfg.battery.soc_max_kwh - obs.state.soc_bat_kwh) / (cfg.battery.eta_c * dt)),
        )
        max_d = min(
            cfg.battery.p_max_kw,
            max(0.0, (obs.state.soc_bat_kwh - cfg.battery.soc_min_kwh) * cfg.battery.eta_d / dt),
        )
        p_gen_max = cfg.genset.p_max_kw if cfg.genset.enabled else 0.0

        m = pyo.ConcreteModel()
        m.p_pv = pyo.Var(bounds=(0.0, obs.pv_max_kw))
        m.p_c = pyo.Var(bounds=(0.0, max_c))
        m.p_d = pyo.Var(bounds=(0.0, max_d))
        m.p_gen = pyo.Var(bounds=(0.0, p_gen_max))

        m.bal = pyo.Constraint(expr=m.p_pv + m.p_d + m.p_gen - m.p_c == obs.load_kw)
        m.obj = pyo.Objective(
            expr=cfg.genset.fuel_cost_eur_kwh * m.p_gen
            + cfg.economics.eps_bat_eur_kwh * (m.p_c + m.p_d),
            sense=pyo.minimize,
        )

        tc = solve_pyomo_model(m)
        if tc != pyo.TerminationCondition.optimal:
            raise ValueError(
                f"LP Problem (1) infeasible at {obs.timestamp}: "
                f"load={obs.load_kw:.2f} kW > max_supply="
                f"{obs.pv_max_kw + max_d + p_gen_max:.2f} kW (status={tc})"
            )
        return Action(
            p_pv_kw=float(pyo.value(m.p_pv)),
            p_bat_charge_kw=float(pyo.value(m.p_c)),
            p_bat_discharge_kw=float(pyo.value(m.p_d)),
            p_gen_kw=float(pyo.value(m.p_gen)),
        )


class SlackRealtimeLPController(BaseController):
    """
    Pyomo LP Problem (2) with non-negative slack variables p^+, p^- >= 0.
    Always feasible; supports graceful load shedding and generation spill.
    """

    name = "LP_Prob2 (Slacks)"

    def act(self, obs: Observation, forecast: Forecast | None = None) -> Action:
        cfg = self.config
        dt = cfg.dt_hours
        max_c = min(
            cfg.battery.p_max_kw,
            max(0.0, (cfg.battery.soc_max_kwh - obs.state.soc_bat_kwh) / (cfg.battery.eta_c * dt)),
        )
        max_d = min(
            cfg.battery.p_max_kw,
            max(0.0, (obs.state.soc_bat_kwh - cfg.battery.soc_min_kwh) * cfg.battery.eta_d / dt),
        )
        p_gen_max = cfg.genset.p_max_kw if cfg.genset.enabled else 0.0

        m = pyo.ConcreteModel()
        m.p_pv = pyo.Var(bounds=(0.0, obs.pv_max_kw))
        m.p_c = pyo.Var(bounds=(0.0, max_c))
        m.p_d = pyo.Var(bounds=(0.0, max_d))
        m.p_gen = pyo.Var(bounds=(0.0, p_gen_max))
        m.p_plus = pyo.Var(within=pyo.NonNegativeReals)
        m.p_minus = pyo.Var(within=pyo.NonNegativeReals)

        m.bal = pyo.Constraint(
            expr=m.p_pv + m.p_d + m.p_gen - m.p_c + m.p_minus - m.p_plus == obs.load_kw
        )
        eps_d = cfg.economics.eps_bat_eur_kwh
        eps_c = 0.8 * eps_d
        m.obj = pyo.Objective(
            expr=cfg.genset.fuel_cost_eur_kwh * m.p_gen
            + eps_d * m.p_d
            - eps_c * m.p_c
            + cfg.economics.spill_penalty_eur_kwh * m.p_plus
            + cfg.economics.shed_penalty_eur_kwh * m.p_minus,
            sense=pyo.minimize,
        )

        tc = solve_pyomo_model(m)
        if tc != pyo.TerminationCondition.optimal:
            raise RuntimeError(f"Slack RT LP failed: {tc}")

        return Action(
            p_pv_kw=float(pyo.value(m.p_pv)),
            p_bat_charge_kw=float(pyo.value(m.p_c)),
            p_bat_discharge_kw=float(pyo.value(m.p_d)),
            p_gen_kw=float(pyo.value(m.p_gen)),
        )


class GridTiedRTController(BaseController):
    """
    Pyomo Grid-Tied Real-Time LP with import/export tariffs.
    Note: Because RT optimization is myopic (no future horizon), whenever
    pi_exp > eps_bat + pi_deg, it immediately discharges the battery to export!
    This motivates Stage 3 (Multi-period Operational Planning & MPC).
    """

    name = "LP_Grid (Myopic)"

    def act(self, obs: Observation, forecast: Forecast | None = None) -> Action:
        cfg = self.config
        dt = cfg.dt_hours
        max_c = min(
            cfg.battery.p_max_kw,
            max(0.0, (cfg.battery.soc_max_kwh - obs.state.soc_bat_kwh) / (cfg.battery.eta_c * dt)),
        )
        max_d = min(
            cfg.battery.p_max_kw,
            max(0.0, (obs.state.soc_bat_kwh - cfg.battery.soc_min_kwh) * cfg.battery.eta_d / dt),
        )
        p_gen_max = cfg.genset.p_max_kw if cfg.genset.enabled else 0.0
        p_imp_max = cfg.grid.p_imp_max_kw if cfg.grid.connected else 0.0
        p_exp_max = cfg.grid.p_exp_max_kw if cfg.grid.connected else 0.0

        m = pyo.ConcreteModel()
        m.p_pv = pyo.Var(bounds=(0.0, obs.pv_max_kw))
        m.p_c = pyo.Var(bounds=(0.0, max_c))
        m.p_d = pyo.Var(bounds=(0.0, max_d))
        m.p_gen = pyo.Var(bounds=(0.0, p_gen_max))
        m.p_imp = pyo.Var(bounds=(0.0, p_imp_max))
        m.p_exp = pyo.Var(bounds=(0.0, p_exp_max))
        m.p_plus = pyo.Var(within=pyo.NonNegativeReals)
        m.p_minus = pyo.Var(within=pyo.NonNegativeReals)

        m.bal = pyo.Constraint(
            expr=m.p_pv + m.p_d + m.p_gen + m.p_imp - m.p_c - m.p_exp + m.p_minus - m.p_plus
            == obs.load_kw
        )
        m.obj = pyo.Objective(
            expr=obs.pi_imp * m.p_imp
            - obs.pi_exp * m.p_exp
            + cfg.genset.fuel_cost_eur_kwh * m.p_gen
            + (cfg.economics.eps_bat_eur_kwh + cfg.battery.pi_deg_eur_kwh) * (m.p_c + m.p_d)
            + cfg.economics.spill_penalty_eur_kwh * m.p_plus
            + cfg.economics.shed_penalty_eur_kwh * m.p_minus,
            sense=pyo.minimize,
        )

        tc = solve_pyomo_model(m)
        if tc != pyo.TerminationCondition.optimal:
            raise RuntimeError(f"Grid RT LP failed: {tc}")

        return Action(
            p_pv_kw=float(pyo.value(m.p_pv)),
            p_bat_charge_kw=float(pyo.value(m.p_c)),
            p_bat_discharge_kw=float(pyo.value(m.p_d)),
            p_gen_kw=float(pyo.value(m.p_gen)),
            p_imp_kw=float(pyo.value(m.p_imp)),
            p_exp_kw=float(pyo.value(m.p_exp)),
        )


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    cfg_offgrid = MicrogridConfig.from_yaml(root / "configs" / "offgrid_island.yaml")
    df = load_csv(root / "data" / "sample_residential_30d.csv").iloc[:96]  # 24h sample day

    # Inject a 1h evening overload event (18:00-19:00) to test Problem 1 vs Problem 2
    df_overload = df.copy()
    mask_ol = (df_overload.index.hour == 18)
    df_overload.loc[mask_ol, "load_kw"] = 10.5

    sim_off = MicrogridSimulator(cfg_offgrid, df_overload)

    # 1. Demonstrate LP Problem 1 infeasibility on overload
    try:
        sim_off.run(RealtimeLPController())
    except ValueError as exc:
        print(f"[Expected] {exc}")

    # 2. Run RBC and Slack LP on off-grid day
    res_rbc = sim_off.run(RBCController())
    res_slack = sim_off.run(SlackRealtimeLPController())

    # 3. Run Grid-tied RT on grid-connected config
    cfg_grid = MicrogridConfig.from_yaml(root / "configs" / "residential_tou.yaml")
    cfg_grid.shiftable_load.enabled = False
    sim_grid = MicrogridSimulator(cfg_grid, df_overload)
    res_grid = sim_grid.run(GridTiedRTController())

    print("\n=== Stage 1: Real-Time Control KPI Summary (24h w/ 18:00 Overload) ===")
    rows = []
    for res in [res_rbc, res_slack, res_grid]:
        rows.append(
            {
                "Controller": res.controller_name,
                "OPEX [EUR]": round(res.kpis["total_opex_eur"], 2),
                "Fuel [EUR]": round(res.kpis["fuel_cost_eur"], 2),
                "PV Curtail [kWh]": round(res.kpis["pv_curtailment_kwh"], 2),
                "Unserved [kWh]": round(res.kpis["unserved_energy_kwh"], 2),
                "Bat Cycles": round(res.kpis["battery_cycles"], 2),
            }
        )
    print(pd.DataFrame(rows).to_string(index=False))

    # Plot comparison
    fig, axes = plt.subplots(2, 1, figsize=(11, 7), sharex=True)
    hours = range(len(df_overload))
    t_h = [i * cfg_offgrid.dt_hours for i in hours]

    ax = axes[0]
    ax.plot(t_h, res_slack.records_df["load_kw"], "k-", lw=1.5, label="Load [kW]")
    ax.plot(t_h, res_slack.records_df["p_pv_kw"], "orange", lw=1.5, label="PV Used [kW]")
    ax.plot(t_h, res_slack.records_df["p_bat_net_kw"], "tab:blue", lw=1.4, label="Bat Net (+dis/-chg)")
    ax.plot(t_h, res_slack.records_df["p_gen_kw"], "tab:red", lw=1.4, label="Genset [kW]")
    ax.plot(t_h, res_slack.records_df["p_minus_kw"], "m--", lw=1.5, label="Shedding $p^-$ [kW]")
    ax.set_title("Stage 1: Off-Grid Slack LP Dispatch (18:00 Overload Handled Gracefully)")
    ax.set_ylabel("Power [kW]")
    ax.grid(True, alpha=0.3)
    ax.legend(ncol=3, fontsize=8)

    ax = axes[1]
    c_bat = cfg_offgrid.battery.c_bat_kwh
    ax.plot(t_h, 100.0 * res_rbc.records_df["soc_bat_next_kwh"] / c_bat, "k--", lw=1.5, label="RBC SoC [%]")
    ax.plot(t_h, 100.0 * res_slack.records_df["soc_bat_next_kwh"] / c_bat, "tab:blue", lw=1.6, label="Slack LP SoC [%]")
    ax.plot(t_h, 100.0 * res_grid.records_df["soc_bat_next_kwh"] / c_bat, "tab:purple", lw=1.6, label="Grid-Tied RT LP SoC [%] (Myopic dump!)")
    ax.set_title("Battery SoC Comparison: Off-Grid vs. Myopic Grid-Tied RT")
    ax.set_xlabel("Hour of Day [h]")
    ax.set_ylabel("SoC [%]")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)

    plt.tight_layout()
    out = Path(__file__).resolve().parent / "stage1_realtime_comparison.png"
    plt.savefig(out, dpi=150)
    plt.close(fig)
    print(f"Saved Stage 1 figure to {out}")


if __name__ == "__main__":
    main()
