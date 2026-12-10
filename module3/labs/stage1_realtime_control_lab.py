"""
Stage 1 Student Lab: Real-Time Optimization & Control (Pyomo + HiGHS)
=====================================================================

Goal: Implement two real-time BaseController classes and benchmark them inside
MicrogridSimulator on configs/offgrid_island.yaml:
1. StudentRBCController      : Merit-order heuristic (PV -> Battery -> Genset).
2. StudentSlackLPController  : Pyomo LP Problem (2) with slack variables p^+, p^- >= 0.
"""

from __future__ import annotations

from pathlib import Path
import pyomo.environ as pyo

from microgrid_sim import (
    Action,
    BaseController,
    Forecast,
    MicrogridConfig,
    MicrogridSimulator,
    Observation,
    load_csv,
    solve_pyomo_model,
)


class StudentRBCController(BaseController):
    """Merit-order Rule-Based Controller."""

    name = "Student RBC"

    def act(self, obs: Observation, forecast: Forecast | None = None) -> Action:
        cfg = self.config
        dt = cfg.dt_hours

        # Compute instantaneous battery charge/discharge limits [kW]
        max_c = min(
            cfg.battery.p_max_kw,
            max(0.0, (cfg.battery.soc_max_kwh - obs.state.soc_bat_kwh) / (cfg.battery.eta_c * dt)),
        )
        max_d = min(
            cfg.battery.p_max_kw,
            max(0.0, (obs.state.soc_bat_kwh - cfg.battery.soc_min_kwh) * cfg.battery.eta_d / dt),
        )
        p_gen_max = cfg.genset.p_max_kw if cfg.genset.enabled else 0.0

        # TODO: Implement merit-order dispatch for delta = obs.load_kw - obs.pv_max_kw.
        # - If delta <= 0: absorb surplus into battery (up to max_c), curtail excess PV.
        # - If delta > 0: use all PV, discharge battery (up to max_d), then dispatch genset (up to p_gen_max).
        raise NotImplementedError("Implement StudentRBCController.act()")


class StudentSlackLPController(BaseController):
    """Pyomo LP Problem (2) with non-negative slacks p_plus, p_minus >= 0."""

    name = "Student Slack LP"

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

        # TODO: Add power balance constraint and objective function, then call solve_pyomo_model(m).
        # Hint: To match RBC charging behavior on free PV, use +eps_d*p_d - eps_c*p_c with eps_d > eps_c > 0.
        raise NotImplementedError("Implement StudentSlackLPController.act()")


def run_lab() -> None:
    root = Path(__file__).resolve().parent.parent
    cfg = MicrogridConfig.from_yaml(root / "configs" / "offgrid_island.yaml")
    df = load_csv(root / "data" / "sample_residential_30d.csv").iloc[:96]
    df.loc[df.index.hour == 18, "load_kw"] = 10.5  # Evening overload

    sim = MicrogridSimulator(cfg, df)
    res_rbc = sim.run(StudentRBCController())
    res_lp = sim.run(StudentSlackLPController())

    assert abs(res_rbc.kpis["total_opex_eur"] - res_lp.kpis["total_opex_eur"]) < 1e-4
    print("Stage 1 Lab passed! OPEX =", round(res_lp.kpis["total_opex_eur"], 2), "EUR")


if __name__ == "__main__":
    run_lab()
