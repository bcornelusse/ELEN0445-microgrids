"""
Stage 4 Reference Solution: Long-Term Optimal Sizing & Out-of-Sample Validation (Pyomo + HiGHS)
=================================================================================================

1. Solves the 20-year NPV optimal sizing LP in Pyomo + appsi_highs over weighted
   seasonal representative days (summing to 365 days/year) with cyclical storage,
   C-rate bounds, endogenous grid sizing, and fuel_cost=0.19 EUR/kWh (matching opt_5_sizing).
2. Runs the 5 canonical techno-economic sensitivity scenarios.
3. Validates the sized MicrogridConfig out-of-sample in MicrogridSimulator!

Outputs: module3/solutions/stage4_sizing_sensitivities.png
"""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
import pandas as pd
import pyomo.environ as pyo
import matplotlib.pyplot as plt

from microgrid_sim import (
    BaseSizer,
    MicrogridConfig,
    MicrogridSimulator,
    annuity_factor,
    compute_npv,
    generate_representative_days,
    get_highs_solver,
    load_csv,
    solve_pyomo_model,
)
from stage2_forecasting import DirectARXForecaster
from stage3_planning_mpc import DualForecaster, RecedingHorizonMPCController


class PyomoMicrogridSizer(BaseSizer):
    """20-year NPV optimal asset sizing LP in Pyomo + appsi_highs."""

    name = "Pyomo 20-Yr NPV Sizer"

    def __init__(self, allow_grid: bool = True, allow_genset: bool = True, max_grid_kw: float = 15.0, max_gen_kw: float = 15.0):
        self.allow_grid = allow_grid
        self.allow_genset = allow_genset
        self.max_grid_kw = max_grid_kw
        self.max_gen_kw = max_gen_kw

    def size(
        self,
        config_template: MicrogridConfig,
        data_df: pd.DataFrame | None = None,
        rep_days: dict | None = None,
    ) -> tuple[MicrogridConfig, dict[str, Any]]:
        cfg = deepcopy(config_template)
        rep = rep_days if rep_days is not None else generate_representative_days(cfg.economics.dt_minutes)
        day_names = list(rep["days"].keys())
        steps = int(rep["steps_per_day"])
        dt = float(rep["dt_hours"])
        af = annuity_factor(cfg.economics.discount_rate, cfg.economics.horizon_years)

        m = pyo.ConcreteModel()
        m.D = range(len(day_names))
        m.T = range(steps)

        # Investment decision variables
        m.C_pv = pyo.Var(bounds=(0.0, cfg.pv.c_pv_max_kwp))
        m.C_bat = pyo.Var(bounds=(0.0, cfg.battery.c_bat_max_kwh))
        m.P_inv_bat = pyo.Var(bounds=(0.0, cfg.battery.c_bat_max_kwh))
        m.P_gen = pyo.Var(bounds=(0.0, self.max_gen_kw if self.allow_genset else 0.0))
        m.P_grid = pyo.Var(bounds=(0.0, self.max_grid_kw if self.allow_grid else 0.0))

        # Operational variables per representative day & step
        m.p_pv = pyo.Var(m.D, m.T, within=pyo.NonNegativeReals)
        m.p_c = pyo.Var(m.D, m.T, within=pyo.NonNegativeReals)
        m.p_d = pyo.Var(m.D, m.T, within=pyo.NonNegativeReals)
        m.s_bat = pyo.Var(m.D, m.T, within=pyo.NonNegativeReals)
        m.p_gen = pyo.Var(m.D, m.T, within=pyo.NonNegativeReals)
        m.p_imp = pyo.Var(m.D, m.T, within=pyo.NonNegativeReals)
        m.p_exp = pyo.Var(m.D, m.T, within=pyo.NonNegativeReals)
        m.p_minus = pyo.Var(m.D, m.T, within=pyo.NonNegativeReals)

        # Constraints per day & step
        def _pv_limit(mod, d, t):
            pv_pu = float(rep["days"][day_names[d]]["pv_pu"][t])
            return mod.p_pv[d, t] <= pv_pu * mod.C_pv

        def _balance(mod, d, t):
            load_kw = float(rep["days"][day_names[d]]["load_kw"][t])
            return (
                mod.p_pv[d, t] + mod.p_d[d, t] + mod.p_gen[d, t] + mod.p_imp[d, t] + mod.p_minus[d, t]
                - mod.p_c[d, t] - mod.p_exp[d, t]
                == load_kw
            )

        def _soc_cyclical(mod, d, t):
            t_next = (t + 1) % steps
            return mod.s_bat[d, t_next] == mod.s_bat[d, t] + dt * (
                cfg.battery.eta_c * mod.p_c[d, t] - mod.p_d[d, t] / cfg.battery.eta_d
            )

        m.pv_lim = pyo.Constraint(m.D, m.T, rule=_pv_limit)
        m.bal = pyo.Constraint(m.D, m.T, rule=_balance)
        m.soc_cyc = pyo.Constraint(m.D, m.T, rule=_soc_cyclical)
        m.soc_min = pyo.Constraint(m.D, m.T, rule=lambda mod, d, t: mod.s_bat[d, t] >= cfg.battery.soc_min_frac * mod.C_bat)
        m.soc_max = pyo.Constraint(m.D, m.T, rule=lambda mod, d, t: mod.s_bat[d, t] <= cfg.battery.soc_max_frac * mod.C_bat)
        m.bat_c_inv = pyo.Constraint(m.D, m.T, rule=lambda mod, d, t: mod.p_c[d, t] <= mod.P_inv_bat)
        m.bat_d_inv = pyo.Constraint(m.D, m.T, rule=lambda mod, d, t: mod.p_d[d, t] <= mod.P_inv_bat)
        m.bat_c_crate = pyo.Constraint(m.D, m.T, rule=lambda mod, d, t: mod.p_c[d, t] <= cfg.battery.c_rate_max * mod.C_bat)
        m.bat_d_crate = pyo.Constraint(m.D, m.T, rule=lambda mod, d, t: mod.p_d[d, t] <= cfg.battery.c_rate_max * mod.C_bat)
        m.gen_lim = pyo.Constraint(m.D, m.T, rule=lambda mod, d, t: mod.p_gen[d, t] <= mod.P_gen)
        m.imp_lim = pyo.Constraint(m.D, m.T, rule=lambda mod, d, t: mod.p_imp[d, t] <= mod.P_grid)
        m.exp_lim = pyo.Constraint(m.D, m.T, rule=lambda mod, d, t: mod.p_exp[d, t] <= mod.P_grid)

        # CAPEX + discounted 20-year OPEX
        capex_expr = (
            (cfg.pv.capex_eur_kwp + cfg.pv.inv_capex_eur_kw) * m.C_pv
            + cfg.battery.capex_eur_kwh * m.C_bat
            + cfg.battery.inv_capex_eur_kw * m.P_inv_bat
            + cfg.genset.capex_eur_kw * m.P_gen
            + cfg.grid.capex_eur_kw * m.P_grid
        )

        annual_opex_expr = sum(
            float(rep["days"][day_names[d]]["weight"])
            * dt
            * sum(
                cfg.grid.pi_imp_eur_kwh * m.p_imp[d, t]
                - cfg.grid.pi_exp_eur_kwh * m.p_exp[d, t]
                + cfg.genset.fuel_cost_eur_kwh * m.p_gen[d, t]
                + cfg.battery.pi_deg_eur_kwh * (m.p_c[d, t] + m.p_d[d, t])
                + cfg.economics.shed_penalty_eur_kwh * m.p_minus[d, t]
                for t in m.T
            )
            for d in m.D
        )

        m.obj = pyo.Objective(expr=capex_expr + af * annual_opex_expr, sense=pyo.minimize)

        tc = solve_pyomo_model(m)
        if tc != pyo.TerminationCondition.optimal:
            raise RuntimeError(f"Sizing LP failed: {tc}")

        c_pv = float(pyo.value(m.C_pv))
        c_bat = float(pyo.value(m.C_bat))
        p_inv_bat = float(pyo.value(m.P_inv_bat))
        p_gen = float(pyo.value(m.P_gen))
        p_grid = float(pyo.value(m.P_grid))
        capex = float(pyo.value(capex_expr))
        annual_opex = float(pyo.value(annual_opex_expr))
        npv = compute_npv(capex, annual_opex, cfg.economics.discount_rate, cfg.economics.horizon_years)

        sized_cfg = deepcopy(cfg)
        sized_cfg.pv.c_pv_kwp = c_pv
        sized_cfg.pv.p_inv_max_kw = c_pv
        sized_cfg.battery.c_bat_kwh = c_bat
        sized_cfg.battery.p_inv_kw = p_inv_bat
        sized_cfg.genset.enabled = p_gen > 1e-3
        sized_cfg.genset.p_max_kw = p_gen
        sized_cfg.grid.connected = p_grid > 1e-3
        sized_cfg.grid.p_imp_max_kw = p_grid
        sized_cfg.grid.p_exp_max_kw = p_grid

        summary = {
            "C_pv_kwp": c_pv,
            "C_bat_kwh": c_bat,
            "P_inv_bat_kw": p_inv_bat,
            "P_gen_kw": p_gen,
            "P_grid_kw": p_grid,
            "CAPEX_eur": capex,
            "Annual_OPEX_eur": annual_opex,
            "NPV_eur": npv,
        }
        return sized_cfg, summary


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    base_cfg = MicrogridConfig.from_yaml(root / "configs" / "offgrid_island.yaml")
    rep_days = generate_representative_days(base_cfg.economics.dt_minutes)

    scenarios = [
        ("Base (Off-Grid, d=0%)", {"connected": False, "d": 0.0, "exp": 0.0, "fuel": 0.19}),
        ("A: Grid Export 0.10", {"connected": True, "d": 0.0, "exp": 0.10, "fuel": 0.19}),
        ("B: Grid Export 0.20", {"connected": True, "d": 0.0, "exp": 0.20, "fuel": 0.19}),
        ("C: Discount Rate 5%", {"connected": True, "d": 0.05, "exp": 0.10, "fuel": 0.19}),
        ("D: Fuel +0.10 (d=0%)", {"connected": True, "d": 0.0, "exp": 0.05, "fuel": 0.29}),
    ]

    rows = []
    sized_configs: dict[str, MicrogridConfig] = {}

    for label, p in scenarios:
        sc_cfg = deepcopy(base_cfg)
        sc_cfg.economics.discount_rate = p["d"]
        sc_cfg.grid.pi_exp_eur_kwh = p["exp"]
        sc_cfg.genset.fuel_cost_eur_kwh = p["fuel"]
        sizer = PyomoMicrogridSizer(allow_grid=p["connected"], allow_genset=True)
        s_cfg, info = sizer.size(sc_cfg, rep_days=rep_days)
        sized_configs[label] = s_cfg
        rows.append({"Scenario": label, **{k: round(v, 2) for k, v in info.items()}})

    res_df = pd.DataFrame(rows)
    print("\n=== Stage 4: 20-Year Optimal Sizing Sensitivity Analysis ===")
    print(res_df.to_string(index=False))

    # Close the loop: validate Scenario C sized microgrid out-of-sample in MicrogridSimulator
    df_full = load_csv(root / "data" / "sample_residential_30d.csv")
    train_df = df_full.iloc[: 21 * 96]
    test_start, test_end = 21 * 96, 23 * 96  # 48h out-of-sample validation
    horizon = 96

    fc = DualForecaster(
        DirectARXForecaster("pv_pu", horizon=horizon).fit(train_df),
        DirectARXForecaster("load_kw", horizon=horizon, clip_min=0.1, clip_max=None).fit(train_df),
    )
    sc_c_cfg = sized_configs["C: Discount Rate 5%"]
    sim = MicrogridSimulator(sc_c_cfg, df_full)
    val_res = sim.run(
        RecedingHorizonMPCController(horizon, replan_every=4),
        forecaster=fc,
        forecast_horizon=horizon,
        start_step=test_start,
        end_step=test_end,
    )
    print("\n=== Out-of-Sample 48h Validation of Sized Microgrid (Scenario C) ===")
    print(
        f"PV={sc_c_cfg.pv.c_pv_kwp:.2f} kWp, Bat={sc_c_cfg.battery.c_bat_kwh:.2f} kWh, "
        f"Grid={sc_c_cfg.grid.p_imp_max_kw:.2f} kW -> 48h OPEX={val_res.kpis['total_opex_eur']:.2f} EUR, "
        f"Unserved={val_res.kpis['unserved_energy_kwh']:.3f} kWh, Self-Cons={100*val_res.kpis['self_consumption_ratio']:.1f}%"
    )

    # Plot sensitivities
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    x = np.arange(len(res_df))
    w = 0.22

    ax = axes[0]
    ax.bar(x - 1.5 * w, res_df["C_pv_kwp"], width=w, label="PV [kWp]", color="orange")
    ax.bar(x - 0.5 * w, res_df["C_bat_kwh"], width=w, label="Battery [kWh]", color="tab:blue")
    ax.bar(x + 0.5 * w, res_df["P_gen_kw"], width=w, label="Genset [kW]", color="tab:red")
    ax.bar(x + 1.5 * w, res_df["P_grid_kw"], width=w, label="Grid [kW]", color="tab:purple")
    ax.set_xticks(x)
    ax.set_xticklabels([s.split(":")[0] for s in res_df["Scenario"]], rotation=15)
    ax.set_ylabel("Optimal Capacity")
    ax.set_title("Stage 4: Optimal Asset Sizes Across Scenarios")
    ax.grid(True, axis="y", alpha=0.3)
    ax.legend(fontsize=8)

    ax = axes[1]
    colors = ["tab:green" if v > 0 else "tab:gray" for v in res_df["NPV_eur"]]
    ax.bar(x, res_df["NPV_eur"] / 1e3, color=colors)
    ax.axhline(0.0, color="k", lw=1.0)
    ax.set_xticks(x)
    ax.set_xticklabels([s.split(":")[0] for s in res_df["Scenario"]], rotation=15)
    ax.set_ylabel("20-Year NPV [kEUR]")
    ax.set_title("20-Year Net Present Value (Positive = Net Profit!)")
    ax.grid(True, axis="y", alpha=0.3)

    plt.tight_layout()
    out = Path(__file__).resolve().parent / "stage4_sizing_sensitivities.png"
    plt.savefig(out, dpi=150)
    plt.close(fig)
    print(f"Saved Stage 4 figure to {out}")


if __name__ == "__main__":
    main()
