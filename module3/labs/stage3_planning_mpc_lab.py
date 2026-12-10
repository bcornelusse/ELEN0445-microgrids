"""
Stage 3 Student Lab: Operational Planning & Receding Horizon MPC (Pyomo + HiGHS)
================================================================================

Goal: Implement a Pyomo multi-period day-ahead LP and plug it into a closed-loop
RecedingHorizonMPCController inside MicrogridSimulator on configs/residential_tou.yaml.
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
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


def solve_planning_lp(
    cfg: MicrogridConfig,
    pv_max: np.ndarray,
    load: np.ndarray,
    pi_imp: np.ndarray,
    pi_exp: np.ndarray,
    s_bat_init: float,
    s_bat_terminal_min: float,
    p_peak_so_far: float,
    shift_energy_rem: float,
    shift_active_mask: np.ndarray,
) -> dict[str, np.ndarray]:
    """
    TODO: Build and solve the multi-period planning LP in Pyomo + appsi_highs:
    - Variables: p_pv, p_c, p_d, s_bat, p_imp, p_exp, p_flex, p_plus, p_minus, P_peak.
    - Constraints:
      1. Power balance at each step t.
      2. Battery SoC dynamics + terminal constraint s_bat[N] >= s_bat_terminal_min (NOT s_bat_init!).
      3. Peak shaving: p_imp[t] <= P_peak and P_peak >= p_peak_so_far.
      4. Shiftable load energy requirement over first active window.
    """
    raise NotImplementedError("Implement solve_planning_lp()")


class StudentMPCController(BaseController):
    """Closed-loop Receding Horizon MPC controller."""

    name = "Student MPC"

    def __init__(self, horizon_steps: int = 96, replan_every: int = 2):
        self.horizon_steps = horizon_steps
        self.replan_every = replan_every

    def act(self, obs: Observation, forecast: Forecast | None = None) -> Action:
        # TODO: Call solve_planning_lp using obs.state.soc_bat_kwh,
        #       s_bat_terminal_min=self.config.battery.soc_init_kwh,
        #       obs.state.p_peak_so_far_kw, and Stage 2 forecasts for k >= 1.
        raise NotImplementedError("Implement StudentMPCController.act()")


def run_lab() -> None:
    root = Path(__file__).resolve().parent.parent
    cfg = MicrogridConfig.from_yaml(root / "configs" / "residential_tou.yaml")
    df = load_csv(root / "data" / "sample_residential_30d.csv")
    sim = MicrogridSimulator(cfg, df)
    # Plug in your Stage 2 forecaster + StudentMPCController here!
    print("Ready to run Stage 3 Lab with config:", cfg.name, "and steps:", len(df))


if __name__ == "__main__":
    run_lab()
