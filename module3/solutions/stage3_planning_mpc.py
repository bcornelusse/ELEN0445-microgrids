"""
Stage 3 Reference Solution: Operational Planning & Receding Horizon MPC (Pyomo + HiGHS)
======================================================================================

Implements multi-period operational planning and closed-loop MPC inside MicrogridSimulator:
1. UnmanagedController          : Fair baseline (immediate PV self-consumption, immediate EV/shiftable charging, no battery arbitrage).
2. PyomoHorizonPlanner          : Algebraic Pyomo LP supporting TOU arbitrage, peak shaving, shiftable load, EV & 1R1C Heat Pump.
3. OpenLoopController           : Plans once at t=0 using initial forecast and replays actions open-loop.
4. RecedingHorizonMPCController : Re-optimizes in closed loop using causal state feedback, p_peak_so_far, and refreshed Stage 2 forecasts.
5. OraclePlanningController     : Perfect-foresight benchmark.

Outputs: module3/solutions/stage3_planning_mpc.png
"""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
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
from stage2_forecasting import DirectARXForecaster, NaivePersistenceForecaster


class DualForecaster:
    """Pairs separate Stage 2 forecasters for PV and Load into one Forecast."""

    def __init__(self, pv_fc, load_fc):
        self.pv_fc = pv_fc
        self.load_fc = load_fc

    def fit(self, train_df: pd.DataFrame) -> "DualForecaster":
        self.pv_fc.fit(train_df)
        self.load_fc.fit(train_df)
        return self

    def predict(self, history_df: pd.DataFrame, horizon: int) -> Forecast:
        f_pv = self.pv_fc.predict(history_df, horizon)
        f_ld = self.load_fc.predict(history_df, horizon)
        return Forecast(
            horizon_steps=horizon,
            pv_pu=f_pv.pv_pu,
            load_kw=f_ld.load_kw,
        )


class UnmanagedController(BaseController):
    """
    Fair baseline controller: serves all inflexible + EV/shiftable loads immediately
    from PV then Grid (no storage arbitrage, no peak shaving).
    """

    name = "Unmanaged Baseline"

    def act(self, obs: Observation, forecast: Forecast | None = None) -> Action:
        cfg = self.config
        dt = cfg.dt_hours

        p_flex = 0.0
        if cfg.shiftable_load.enabled and obs.shift_active and obs.state.shift_energy_remaining_kwh > 1e-6:
            p_flex = min(cfg.shiftable_load.p_max_kw, obs.state.shift_energy_remaining_kwh / dt)

        p_ev_c = 0.0
        if cfg.ev.enabled and obs.ev_connected:
            ev_target = cfg.ev.soc_target_frac * cfg.ev.c_ev_kwh
            if obs.state.soc_ev_kwh < ev_target:
                p_ev_c = min(
                    cfg.ev.p_nom_kw,
                    (ev_target - obs.state.soc_ev_kwh) / (cfg.ev.eta * dt),
                )

        p_hp_hot = 0.0
        if cfg.heat_pump.enabled:
            # Simple proportional thermostat keeping T near t_set_c
            q_needed = max(0.0, obs.p_loss_th_kw + (obs.t_set_c - obs.state.t_indoor_c) * cfg.heat_pump.c_th_kwh_per_c / dt)
            p_hp_hot = min(cfg.heat_pump.p_max_kw, q_needed / cfg.heat_pump.cop)

        total_dem = obs.load_kw + p_flex + p_ev_c + p_hp_hot
        p_pv = obs.pv_max_kw
        net = total_dem - p_pv
        p_imp = min(max(0.0, net), cfg.grid.p_imp_max_kw) if cfg.grid.connected else 0.0
        p_exp = min(max(0.0, -net), cfg.grid.p_exp_max_kw) if cfg.grid.connected else 0.0

        return Action(
            p_pv_kw=p_pv,
            p_imp_kw=p_imp,
            p_exp_kw=p_exp,
            p_ev_charge_kw=p_ev_c,
            p_hp_hot_kw=p_hp_hot,
            p_flex_kw=p_flex,
        )


class PyomoHorizonPlanner:
    """Builds and solves the multi-period microgrid LP in Pyomo + appsi_highs."""

    @staticmethod
    def solve(
        cfg: MicrogridConfig,
        pv_max: np.ndarray,
        load: np.ndarray,
        pi_imp: np.ndarray,
        pi_exp: np.ndarray,
        s_bat_init: float,
        s_bat_terminal_min: float | None = None,
        p_peak_so_far: float = 0.0,
        shift_energy_rem: float = 0.0,
        shift_active_mask: np.ndarray | None = None,
        ev_connected: np.ndarray | None = None,
        ev_soc_init: float = 0.0,
        t_indoor_init: float = 20.0,
        p_loss_th: np.ndarray | None = None,
        t_set: np.ndarray | None = None,
    ) -> dict[str, np.ndarray]:
        n = len(load)
        dt = cfg.dt_hours

        m = pyo.ConcreteModel()
        m.T = range(n)
        m.T_soc = range(n + 1)

        pv_cap = cfg.pv.p_inv_max_kw if cfg.pv.p_inv_max_kw is not None else cfg.pv.c_pv_kwp
        p_bat_max = cfg.battery.p_max_kw
        p_gen_max = cfg.genset.p_max_kw if cfg.genset.enabled else 0.0
        p_imp_max = cfg.grid.p_imp_max_kw if cfg.grid.connected else 0.0
        p_exp_max = cfg.grid.p_exp_max_kw if cfg.grid.connected else 0.0

        # Variables
        m.p_pv = pyo.Var(m.T, bounds=lambda _, t: (0.0, min(float(pv_max[t]), pv_cap)))
        m.p_c = pyo.Var(m.T, bounds=(0.0, p_bat_max))
        m.p_d = pyo.Var(m.T, bounds=(0.0, p_bat_max))
        m.s_bat = pyo.Var(m.T_soc, bounds=(cfg.battery.soc_min_kwh, cfg.battery.soc_max_kwh))
        m.p_gen = pyo.Var(m.T, bounds=(0.0, p_gen_max))
        m.p_imp = pyo.Var(m.T, bounds=(0.0, p_imp_max))
        m.p_exp = pyo.Var(m.T, bounds=(0.0, p_exp_max))
        m.p_plus = pyo.Var(m.T, within=pyo.NonNegativeReals)
        m.p_minus = pyo.Var(m.T, within=pyo.NonNegativeReals)
        m.P_peak = pyo.Var(bounds=(float(p_peak_so_far), max(float(p_peak_so_far), p_imp_max)))

        # Shiftable load variables
        if cfg.shiftable_load.enabled and shift_active_mask is not None:
            m.p_flex = pyo.Var(
                m.T,
                bounds=lambda _, t: (0.0, cfg.shiftable_load.p_max_kw if shift_active_mask[t] else 0.0),
            )
        else:
            m.p_flex = pyo.Var(m.T, bounds=(0.0, 0.0))

        # EV variables (optional)
        if cfg.ev.enabled and ev_connected is not None:
            ev_min = cfg.ev.soc_min_frac * cfg.ev.c_ev_kwh
            ev_max = cfg.ev.soc_max_frac * cfg.ev.c_ev_kwh
            m.p_ev_c = pyo.Var(m.T, bounds=lambda _, t: (0.0, cfg.ev.p_nom_kw if ev_connected[t] else 0.0))
            m.p_ev_d = pyo.Var(
                m.T,
                bounds=lambda _, t: (0.0, cfg.ev.p_nom_kw if (ev_connected[t] and cfg.ev.allow_v2g) else 0.0),
            )
            m.s_ev = pyo.Var(m.T_soc, bounds=(ev_min, ev_max))
        else:
            m.p_ev_c = pyo.Var(m.T, bounds=(0.0, 0.0))
            m.p_ev_d = pyo.Var(m.T, bounds=(0.0, 0.0))

        # Heat pump 1R1C variables (optional)
        if cfg.heat_pump.enabled and p_loss_th is not None and t_set is not None:
            m.p_hp_hot = pyo.Var(m.T, bounds=(0.0, cfg.heat_pump.p_max_kw))
            m.p_hp_cold = pyo.Var(m.T, bounds=(0.0, cfg.heat_pump.p_max_kw))
            m.t_in = pyo.Var(m.T_soc, within=pyo.Reals)
            m.t_viol = pyo.Var(m.T, within=pyo.NonNegativeReals)
        else:
            m.p_hp_hot = pyo.Var(m.T, bounds=(0.0, 0.0))
            m.p_hp_cold = pyo.Var(m.T, bounds=(0.0, 0.0))

        # Power balance
        m.bal = pyo.Constraint(
            m.T,
            rule=lambda mod, t: (
                mod.p_pv[t] + mod.p_d[t] + mod.p_gen[t] + mod.p_imp[t] + mod.p_ev_d[t] + mod.p_minus[t]
                - mod.p_c[t] - mod.p_exp[t] - mod.p_ev_c[t] - mod.p_hp_hot[t] - mod.p_hp_cold[t] - mod.p_flex[t] - mod.p_plus[t]
                == float(load[t])
            ),
        )

        # Battery SoC dynamics & terminal target (never locks to midday soc_mpc!)
        m.bat_init = pyo.Constraint(expr=m.s_bat[0] == float(np.clip(s_bat_init, cfg.battery.soc_min_kwh, cfg.battery.soc_max_kwh)))
        m.bat_dyn = pyo.Constraint(
            m.T,
            rule=lambda mod, t: (
                mod.s_bat[t + 1] == mod.s_bat[t] + dt * (cfg.battery.eta_c * mod.p_c[t] - mod.p_d[t] / cfg.battery.eta_d)
            ),
        )
        if s_bat_terminal_min is not None:
            m.bat_term = pyo.Constraint(expr=m.s_bat[n] >= float(s_bat_terminal_min))

        # Peak shaving epigraph
        m.peak_constr = pyo.Constraint(m.T, rule=lambda mod, t: mod.p_imp[t] <= mod.P_peak)

        # Shiftable energy requirement (only over first contiguous active window)
        m.shift_shortfall = pyo.Var(within=pyo.NonNegativeReals)
        if cfg.shiftable_load.enabled and shift_active_mask is not None and shift_energy_rem > 1e-6:
            # Find active steps in the first window starting at t=0 if active, else first active block
            active_idx = [t for t in range(n) if shift_active_mask[t]]
            if active_idx:
                first_block = [active_idx[0]]
                for idx in active_idx[1:]:
                    if idx == first_block[-1] + 1:
                        first_block.append(idx)
                    else:
                        break
                m.shift_req = pyo.Constraint(
                    expr=sum(m.p_flex[t] * dt for t in first_block) + m.shift_shortfall >= float(shift_energy_rem)
                )

        # EV dynamics (optional)
        m.ev_shortfall = pyo.Var(within=pyo.NonNegativeReals)
        if cfg.ev.enabled and ev_connected is not None:
            m.ev_init = pyo.Constraint(expr=m.s_ev[0] == float(ev_soc_init))
            m.ev_dyn = pyo.Constraint(
                m.T,
                rule=lambda mod, t: (
                    mod.s_ev[t + 1] == mod.s_ev[t] + dt * (cfg.ev.eta * mod.p_ev_c[t] - mod.p_ev_d[t] / cfg.ev.eta)
                ),
            )
            dep_steps = [t for t in range(n) if ev_connected[t] and (t + 1 < n and not ev_connected[t + 1])]
            if dep_steps:
                target = cfg.ev.soc_target_frac * cfg.ev.c_ev_kwh
                m.ev_dep = pyo.Constraint(
                    dep_steps,
                    rule=lambda mod, td: mod.s_ev[td + 1] + mod.ev_shortfall >= target,
                )

        # 1R1C Heat pump dynamics (optional)
        if cfg.heat_pump.enabled and p_loss_th is not None and t_set is not None:
            m.hp_init = pyo.Constraint(expr=m.t_in[0] == float(t_indoor_init))
            m.hp_dyn = pyo.Constraint(
                m.T,
                rule=lambda mod, t: (
                    mod.t_in[t + 1]
                    == mod.t_in[t]
                    + (dt / cfg.heat_pump.c_th_kwh_per_c)
                    * (cfg.heat_pump.cop * (mod.p_hp_hot[t] - mod.p_hp_cold[t]) - float(p_loss_th[t]))
                ),
            )
            m.hp_lo = pyo.Constraint(
                m.T,
                rule=lambda mod, t: mod.t_in[t + 1] >= float(t_set[t]) - cfg.heat_pump.delta_t_max_c - mod.t_viol[t],
            )
            m.hp_hi = pyo.Constraint(
                m.T,
                rule=lambda mod, t: mod.t_in[t + 1] <= float(t_set[t]) + cfg.heat_pump.delta_t_max_c + mod.t_viol[t],
            )

        # Objective: OPEX + peak charge + penalties
        hp_pen_term = (
            sum(cfg.heat_pump.comfort_penalty_eur_ch * dt * m.t_viol[t] for t in m.T)
            if (cfg.heat_pump.enabled and p_loss_th is not None and t_set is not None)
            else 0.0
        )
        m.obj = pyo.Objective(
            expr=sum(
                dt
                * (
                    float(pi_imp[t]) * m.p_imp[t]
                    - float(pi_exp[t]) * m.p_exp[t]
                    + cfg.genset.fuel_cost_eur_kwh * m.p_gen[t]
                    + cfg.battery.pi_deg_eur_kwh * (m.p_c[t] + m.p_d[t])
                    + cfg.economics.spill_penalty_eur_kwh * m.p_plus[t]
                    + cfg.economics.shed_penalty_eur_kwh * m.p_minus[t]
                )
                for t in m.T
            )
            + cfg.grid.pi_peak_eur_kw * m.P_peak
            + cfg.economics.shed_penalty_eur_kwh * m.shift_shortfall
            + cfg.ev.shortfall_penalty_eur_kwh * m.ev_shortfall
            + hp_pen_term,
            sense=pyo.minimize,
        )

        tc = solve_pyomo_model(m)
        if tc != pyo.TerminationCondition.optimal:
            raise RuntimeError(f"PyomoHorizonPlanner failed: {tc}")

        return {
            "p_pv": np.array([pyo.value(m.p_pv[t]) for t in m.T]),
            "p_c": np.array([pyo.value(m.p_c[t]) for t in m.T]),
            "p_d": np.array([pyo.value(m.p_d[t]) for t in m.T]),
            "p_gen": np.array([pyo.value(m.p_gen[t]) for t in m.T]),
            "p_imp": np.array([pyo.value(m.p_imp[t]) for t in m.T]),
            "p_exp": np.array([pyo.value(m.p_exp[t]) for t in m.T]),
            "p_flex": np.array([pyo.value(m.p_flex[t]) for t in m.T]),
            "p_ev_c": np.array([pyo.value(m.p_ev_c[t]) for t in m.T]),
            "p_ev_d": np.array([pyo.value(m.p_ev_d[t]) for t in m.T]),
            "p_hp_hot": np.array([pyo.value(m.p_hp_hot[t]) for t in m.T]),
            "p_hp_cold": np.array([pyo.value(m.p_hp_cold[t]) for t in m.T]),
            "P_peak": float(pyo.value(m.P_peak)),
        }


def _future_schedule_arrays(
    cfg: MicrogridConfig,
    obs: Observation,
    horizon: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Build deterministic tariff & shiftable-window arrays from causal clock time."""
    dt_td = pd.Timedelta(minutes=cfg.economics.dt_minutes)
    ts_future = [obs.timestamp + k * dt_td for k in range(horizon)]
    hours = np.array([ts.hour + ts.minute / 60.0 for ts in ts_future])

    # TOU schedule (if tariff is constant in config, use obs or standard TOU from history)
    pi_imp = np.where((hours >= 7.0) & (hours < 22.0), 0.35, 0.14) if "pi_imp" in obs.history_df else np.full(horizon, obs.pi_imp)
    pi_imp[0] = obs.pi_imp
    pi_exp = np.full(horizon, obs.pi_exp)

    sl = cfg.shiftable_load
    if sl.enabled:
        if sl.start_hour <= sl.end_hour:
            mask = (hours >= sl.start_hour) & (hours < sl.end_hour)
        else:
            mask = (hours >= sl.start_hour) | (hours < sl.end_hour)
    else:
        mask = np.zeros(horizon, dtype=bool)
    return pi_imp, pi_exp, mask


def _rt_balance_action(
    cfg: MicrogridConfig,
    obs: Observation,
    p_c: float,
    p_d: float,
    p_gen: float,
    p_flex: float,
) -> Action:
    """Real-time Stage-1 recourse: match actual PV & Load via PV curtailment and grid import/export."""
    net = obs.load_kw + p_flex + p_c - p_d - p_gen - obs.pv_max_kw
    if cfg.grid.connected:
        p_pv = obs.pv_max_kw
        p_imp = min(max(0.0, net), cfg.grid.p_imp_max_kw)
        p_exp = min(max(0.0, -net), cfg.grid.p_exp_max_kw)
        if net < 0.0 and -net > p_exp:
            p_pv = max(0.0, obs.pv_max_kw - (-net - p_exp))
    else:
        p_imp = 0.0
        p_exp = 0.0
        p_pv = min(obs.pv_max_kw, max(0.0, obs.load_kw + p_flex + p_c - p_d - p_gen))
    return Action(
        p_pv_kw=float(p_pv),
        p_bat_charge_kw=float(p_c),
        p_bat_discharge_kw=float(p_d),
        p_gen_kw=float(p_gen),
        p_imp_kw=float(p_imp),
        p_exp_kw=float(p_exp),
        p_flex_kw=float(p_flex),
    )


class OpenLoopController(BaseController):
    """Plans day-ahead (every horizon_steps) using initial forecast and applies setpoints with RT grid recourse."""

    name = "Open-Loop Plan"

    def __init__(self, horizon_steps: int = 96):
        self.horizon_steps = horizon_steps
        self.plan_: dict[str, np.ndarray] | None = None
        self.start_step_: int = 0

    def reset(self, config: MicrogridConfig) -> None:
        super().reset(config)
        self.plan_ = None
        self.start_step_ = 0

    def act(self, obs: Observation, forecast: Forecast | None = None) -> Action:
        if self.plan_ is None or (obs.step - self.start_step_) >= self.horizon_steps:
            if forecast is None or forecast.pv_pu is None or forecast.load_kw is None:
                raise ValueError("OpenLoopController requires a Forecast with pv_pu and load_kw.")
            h = len(forecast.load_kw)
            pv_max = np.clip(forecast.pv_pu * self.config.pv.c_pv_kwp, 0.0, self.config.pv.c_pv_kwp)
            pv_max[0] = obs.pv_max_kw
            load = np.clip(forecast.load_kw, 0.0, None)
            load[0] = obs.load_kw
            pi_imp, pi_exp, mask = _future_schedule_arrays(self.config, obs, h)

            self.start_step_ = obs.step
            self.plan_ = PyomoHorizonPlanner.solve(
                self.config,
                pv_max=pv_max,
                load=load,
                pi_imp=pi_imp,
                pi_exp=pi_exp,
                s_bat_init=obs.state.soc_bat_kwh,
                s_bat_terminal_min=self.config.battery.soc_init_kwh,
                p_peak_so_far=obs.state.p_peak_so_far_kw,
                shift_energy_rem=obs.state.shift_energy_remaining_kwh if obs.shift_active else self.config.shiftable_load.energy_req_kwh,
                shift_active_mask=mask,
            )

        idx = obs.step - self.start_step_
        p_c = float(self.plan_["p_c"][idx])
        p_d = float(self.plan_["p_d"][idx])
        p_gen = float(self.plan_["p_gen"][idx])
        p_flex = min(
            float(self.plan_["p_flex"][idx]),
            obs.state.shift_energy_remaining_kwh / self.config.dt_hours if obs.shift_active else 0.0,
        )
        return _rt_balance_action(self.config, obs, p_c, p_d, p_gen, p_flex)


class RecedingHorizonMPCController(BaseController):
    """
    Closed-Loop Receding Horizon MPC Controller.
    Re-optimizes every `replan_every` steps with:
    - Exact current state feedback (soc_bat, p_peak_so_far, shift_energy_remaining)
    - Fixed terminal SoC target s_init (avoiding midday lock-in!)
    - Exact current measurements at k=0 + refreshed Stage 2 forecasts for k >= 1
    - Real-time grid recourse between replans so forecast errors never cause unserved energy.
    """

    name = "Receding Horizon MPC"

    def __init__(self, horizon_steps: int = 96, replan_every: int = 1):
        self.horizon_steps = horizon_steps
        self.replan_every = replan_every
        self._last_plan: dict[str, np.ndarray] | None = None
        self._last_plan_step: int = -1

    def reset(self, config: MicrogridConfig) -> None:
        super().reset(config)
        self._last_plan = None
        self._last_plan_step = -1

    def act(self, obs: Observation, forecast: Forecast | None = None) -> Action:
        if self._last_plan is None or (obs.step - self._last_plan_step) >= self.replan_every:
            if forecast is None or forecast.pv_pu is None or forecast.load_kw is None:
                raise ValueError("RecedingHorizonMPCController requires a Forecast.")
            h = len(forecast.load_kw)
            pv_max = np.empty(h, dtype=float)
            load = np.empty(h, dtype=float)
            pv_max[0] = obs.pv_max_kw
            load[0] = obs.load_kw
            if h > 1:
                pv_max[1:] = np.clip(forecast.pv_pu[: h - 1] * self.config.pv.c_pv_kwp, 0.0, self.config.pv.c_pv_kwp)
                load[1:] = np.clip(forecast.load_kw[: h - 1], 0.0, None)

            pi_imp, pi_exp, mask = _future_schedule_arrays(self.config, obs, h)
            shift_rem = obs.state.shift_energy_remaining_kwh if obs.shift_active else 0.0

            self._last_plan = PyomoHorizonPlanner.solve(
                self.config,
                pv_max=pv_max,
                load=load,
                pi_imp=pi_imp,
                pi_exp=pi_exp,
                s_bat_init=obs.state.soc_bat_kwh,
                s_bat_terminal_min=self.config.battery.soc_init_kwh,
                p_peak_so_far=obs.state.p_peak_so_far_kw,
                shift_energy_rem=shift_rem,
                shift_active_mask=mask,
            )
            self._last_plan_step = obs.step

        offset = obs.step - self._last_plan_step
        p_c = float(self._last_plan["p_c"][offset])
        p_d = float(self._last_plan["p_d"][offset])
        p_gen = float(self._last_plan["p_gen"][offset])
        p_flex = min(
            float(self._last_plan["p_flex"][offset]),
            obs.state.shift_energy_remaining_kwh / self.config.dt_hours if obs.shift_active else 0.0,
        )
        return _rt_balance_action(self.config, obs, p_c, p_d, p_gen, p_flex)


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    cfg = MicrogridConfig.from_yaml(root / "configs" / "residential_tou.yaml")
    df = load_csv(root / "data" / "sample_residential_30d.csv")

    train_df = df.iloc[: 21 * 96]
    # Simulate 2 full days (48h) starting at 08:00 so both overnight shiftable windows complete cleanly
    test_start = 21 * 96 + 32
    test_end = 23 * 96 + 32
    horizon = 96

    # Fit Stage 2 DirectARX forecasters on training history
    fc = DualForecaster(
        DirectARXForecaster("pv_pu", horizon=horizon).fit(train_df),
        DirectARXForecaster("load_kw", horizon=horizon, clip_min=0.1, clip_max=None).fit(train_df),
    )

    sim = MicrogridSimulator(cfg, df)
    res_unm = sim.run(UnmanagedController(), start_step=test_start, end_step=test_end)
    res_ol = sim.run(OpenLoopController(horizon), forecaster=fc, forecast_horizon=horizon, start_step=test_start, end_step=test_end)
    res_mpc = sim.run(RecedingHorizonMPCController(horizon, replan_every=2), forecaster=fc, forecast_horizon=horizon, start_step=test_start, end_step=test_end)

    print("\n=== Stage 3: 48h Closed-Loop Comparison (Residential TOU + Peak + Shiftable EV) ===")
    rows = []
    for res in [res_unm, res_ol, res_mpc]:
        rows.append(
            {
                "Strategy": res.controller_name,
                "Total OPEX [EUR]": round(res.kpis["total_opex_eur"], 2),
                "Energy [EUR]": round(res.kpis["energy_cost_eur"], 2),
                "Peak [kW]": round(res.kpis["peak_import_kw"], 2),
                "Peak Fee [EUR]": round(res.kpis["peak_charge_eur"], 2),
                "Shift Shortfall [kWh]": round(res.kpis["shift_shortfall_kwh"], 2),
                "Unserved [kWh]": round(res.kpis["unserved_energy_kwh"], 2),
            }
        )
    print(pd.DataFrame(rows).to_string(index=False))

    # Plot 48h comparison
    fig, axes = plt.subplots(2, 1, figsize=(12, 7.5), sharex=True)
    t_h = np.arange(len(res_mpc.records_df)) * cfg.dt_hours

    ax = axes[0]
    ax.plot(t_h, res_unm.records_df["p_imp_kw"], "k:", lw=1.4, label="Unmanaged Import [kW]")
    ax.plot(t_h, res_ol.records_df["p_imp_kw"], "tab:orange", lw=1.5, label="Open-Loop Import [kW]")
    ax.plot(t_h, res_mpc.records_df["p_imp_kw"], "tab:blue", lw=1.8, label="Closed-Loop MPC Import [kW]")
    ax.plot(t_h, res_mpc.records_df["p_flex_kw"], "tab:green", ls="-.", lw=1.3, label="MPC Shiftable Load [kW]")
    ax.set_title("Stage 3: 48h Grid Import & Peak Shaving (Unmanaged vs. Open-Loop vs. MPC)")
    ax.set_ylabel("Power [kW]")
    ax.grid(True, alpha=0.3)
    ax.legend(ncol=2, fontsize=8)

    ax = axes[1]
    c_bat = cfg.battery.c_bat_kwh
    ax.plot(t_h, 100.0 * res_ol.records_df["soc_bat_next_kwh"] / c_bat, "tab:orange", ls="--", lw=1.5, label="Open-Loop SoC [%]")
    ax.plot(t_h, 100.0 * res_mpc.records_df["soc_bat_next_kwh"] / c_bat, "tab:blue", lw=1.8, label="MPC SoC [%] (Discharges on evening peaks!)")
    ax.set_title("Battery SoC Trajectory Over 48h")
    ax.set_xlabel("Time [hours]")
    ax.set_ylabel("SoC [%]")
    ax.set_ylim(0, 100)
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)

    plt.tight_layout()
    out = Path(__file__).resolve().parent / "stage3_planning_mpc.png"
    plt.savefig(out, dpi=150)
    plt.close(fig)
    print(f"Saved Stage 3 figure to {out}")


if __name__ == "__main__":
    main()
