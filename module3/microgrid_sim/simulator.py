"""Causal physics simulation engine for ELEN0445 Module 3."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import MicrogridConfig
from .interfaces import BaseController, BaseForecaster
from .metrics import compute_operational_kpis
from .models import Action, Forecast, MicrogridState, Observation, SimulationResult


class MicrogridSimulator:
    """
    Causal discrete-time microgrid simulator.

    Enforces physical bounds, asymmetrical battery efficiencies, EV connection/trip
    energy, 1R1C building thermal dynamics, shiftable load windows, and exact
    energy balance with zero future data leakage into observations.
    """

    def __init__(self, config: MicrogridConfig, data_df: pd.DataFrame):
        self.config = config
        self.data = data_df.copy()
        if "load_kw" not in self.data.columns or "pv_pu" not in self.data.columns:
            raise ValueError("data_df must contain 'load_kw' and 'pv_pu' columns.")

    def _is_shift_active(self, ts: pd.Timestamp) -> bool:
        sl = self.config.shiftable_load
        if not sl.enabled:
            return False
        h = ts.hour + ts.minute / 60.0
        if sl.start_hour <= sl.end_hour:
            return sl.start_hour <= h < sl.end_hour
        return (h >= sl.start_hour) or (h < sl.end_hour)

    def run(
        self,
        controller: BaseController,
        forecaster: BaseForecaster | None = None,
        forecast_horizon: int = 0,
        start_step: int = 0,
        end_step: int | None = None,
    ) -> SimulationResult:
        cfg = self.config
        dt = cfg.dt_hours
        n_total = len(self.data)
        end_idx = n_total if end_step is None else min(end_step, n_total)
        if start_step < 0 or start_step >= end_idx:
            raise ValueError(f"Invalid simulation slice [{start_step}, {end_idx}).")

        controller.reset(cfg)

        state = MicrogridState(
            soc_bat_kwh=cfg.battery.soc_init_kwh,
            soc_ev_kwh=cfg.ev.soc_init_frac * cfg.ev.c_ev_kwh if cfg.ev.enabled else 0.0,
            t_indoor_c=cfg.heat_pump.t_init_c if cfg.heat_pump.enabled else 20.0,
            p_peak_so_far_kw=0.0,
            shift_energy_remaining_kwh=0.0,
        )

        # Pre-compute shift window active mask over full dataframe
        shift_active_arr = np.array([self._is_shift_active(ts) for ts in self.data.index], dtype=bool)
        ev_conn_arr = (
            self.data["ev_connected"].to_numpy(dtype=int) > 0
            if cfg.ev.enabled and "ev_connected" in self.data.columns
            else np.zeros(n_total, dtype=int)
        )
        ev_trip_arr = (
            self.data["ev_trip_kwh"].to_numpy(dtype=float)
            if cfg.ev.enabled and "ev_trip_kwh" in self.data.columns
            else np.zeros(n_total, dtype=float)
        )

        records: list[dict] = []

        for t in range(start_step, end_idx):
            row = self.data.iloc[t]
            ts = self.data.index[t]

            # Update shiftable window activation
            shift_now = bool(shift_active_arr[t])
            shift_prev = bool(shift_active_arr[t - 1]) if t > start_step else False
            if cfg.shiftable_load.enabled and shift_now and not shift_prev:
                state.shift_energy_remaining_kwh = cfg.shiftable_load.energy_req_kwh
            if not shift_now:
                state.shift_energy_remaining_kwh = 0.0

            # Remaining steps in current active shift window (causal count)
            shift_steps_rem = 0
            if shift_now:
                k = t
                while k < n_total and shift_active_arr[k]:
                    shift_steps_rem += 1
                    k += 1

            # Handle EV arrival / departure events
            ev_conn = bool(ev_conn_arr[t])
            ev_prev = bool(ev_conn_arr[t - 1]) if t > start_step else False
            ev_arriving = ev_conn and (not ev_prev or t == start_step)
            ev_departing = ev_conn and (t + 1 < n_total and not bool(ev_conn_arr[t + 1]))

            if cfg.ev.enabled and ev_arriving:
                # Deduct trip energy consumed while away (bounded by EV min SoC)
                trip = float(ev_trip_arr[t])
                if trip > 0.0:
                    state.soc_ev_kwh = max(
                        cfg.ev.soc_min_frac * cfg.ev.c_ev_kwh,
                        state.soc_ev_kwh - trip,
                    )

            pi_imp = float(row["pi_imp"]) if "pi_imp" in row else cfg.grid.pi_imp_eur_kwh
            pi_exp = float(row["pi_exp"]) if "pi_exp" in row else cfg.grid.pi_exp_eur_kwh
            load_kw = float(max(0.0, row["load_kw"]))
            pv_max_kw = float(max(0.0, row["pv_pu"]) * cfg.pv.c_pv_kwp)
            p_loss_th = float(row["p_loss_th"]) if "p_loss_th" in row else 0.0
            t_set_c = float(row["t_set_c"]) if "t_set_c" in row else 20.0

            # Strictly causal observation: history sliced only up to t (inclusive)
            history_slice = self.data.iloc[: t + 1].copy()

            obs = Observation(
                step=t,
                timestamp=ts,
                state=MicrogridState(
                    soc_bat_kwh=state.soc_bat_kwh,
                    soc_ev_kwh=state.soc_ev_kwh,
                    t_indoor_c=state.t_indoor_c,
                    p_peak_so_far_kw=state.p_peak_so_far_kw,
                    shift_energy_remaining_kwh=state.shift_energy_remaining_kwh,
                ),
                load_kw=load_kw,
                pv_max_kw=pv_max_kw,
                pi_imp=pi_imp,
                pi_exp=pi_exp,
                ev_connected=ev_conn,
                ev_arriving=ev_arriving,
                ev_departing=ev_departing,
                p_loss_th_kw=p_loss_th,
                t_set_c=t_set_c,
                shift_active=shift_now,
                shift_steps_remaining=shift_steps_rem,
                history_df=history_slice,
            )

            forecast: Forecast | None = None
            if forecaster is not None and forecast_horizon > 0:
                forecast = forecaster.predict(history_slice, forecast_horizon)

            action = controller.act(obs, forecast)

            # Enforce physical limits on action
            pv_inv_cap = cfg.pv.p_inv_max_kw if cfg.pv.p_inv_max_kw is not None else cfg.pv.c_pv_kwp
            p_pv = float(np.clip(action.p_pv_kw, 0.0, min(pv_max_kw, pv_inv_cap)))

            # Battery physical power & SoC bounds
            p_bat_max = cfg.battery.p_max_kw
            if cfg.battery.c_bat_kwh > 0.0:
                max_c_soc = max(0.0, (cfg.battery.soc_max_kwh - state.soc_bat_kwh) / (cfg.battery.eta_c * dt))
                max_d_soc = max(0.0, (state.soc_bat_kwh - cfg.battery.soc_min_kwh) * cfg.battery.eta_d / dt)
                p_c = float(np.clip(action.p_bat_charge_kw, 0.0, min(p_bat_max, max_c_soc)))
                p_d = float(np.clip(action.p_bat_discharge_kw, 0.0, min(p_bat_max, max_d_soc)))
                # Prevent non-physical simultaneous charge+discharge in physics step if requested
                if p_c > 0 and p_d > 0:
                    if p_c >= p_d:
                        p_c, p_d = p_c - p_d, 0.0
                    else:
                        p_c, p_d = 0.0, p_d - p_c
                soc_bat_next = state.soc_bat_kwh + dt * (cfg.battery.eta_c * p_c - p_d / cfg.battery.eta_d)
                soc_bat_next = float(np.clip(soc_bat_next, cfg.battery.soc_min_kwh, cfg.battery.soc_max_kwh))
            else:
                p_c = 0.0
                p_d = 0.0
                soc_bat_next = 0.0

            # Genset bounds
            if cfg.genset.enabled and cfg.genset.p_max_kw > 0.0:
                p_gen = float(np.clip(action.p_gen_kw, 0.0, cfg.genset.p_max_kw))
            else:
                p_gen = 0.0

            # Grid bounds
            if cfg.grid.connected:
                p_imp = float(np.clip(action.p_imp_kw, 0.0, cfg.grid.p_imp_max_kw))
                p_exp = float(np.clip(action.p_exp_kw, 0.0, cfg.grid.p_exp_max_kw))
            else:
                p_imp = 0.0
                p_exp = 0.0

            # EV physical bounds
            ev_shortfall = 0.0
            if cfg.ev.enabled and ev_conn:
                ev_min = cfg.ev.soc_min_frac * cfg.ev.c_ev_kwh
                ev_max = cfg.ev.soc_max_frac * cfg.ev.c_ev_kwh
                max_ev_c = min(cfg.ev.p_nom_kw, max(0.0, (ev_max - state.soc_ev_kwh) / (cfg.ev.eta * dt)))
                p_ev_c = float(np.clip(action.p_ev_charge_kw, 0.0, max_ev_c))
                if cfg.ev.allow_v2g:
                    max_ev_d = min(cfg.ev.p_nom_kw, max(0.0, (state.soc_ev_kwh - ev_min) * cfg.ev.eta / dt))
                    p_ev_d = float(np.clip(action.p_ev_discharge_kw, 0.0, max_ev_d))
                else:
                    p_ev_d = 0.0
                soc_ev_next = float(
                    np.clip(
                        state.soc_ev_kwh + dt * (cfg.ev.eta * p_ev_c - p_ev_d / cfg.ev.eta),
                        ev_min,
                        ev_max,
                    )
                )
                if ev_departing:
                    target_kwh = cfg.ev.soc_target_frac * cfg.ev.c_ev_kwh
                    ev_shortfall = max(0.0, target_kwh - soc_ev_next)
            else:
                p_ev_c, p_ev_d = 0.0, 0.0
                soc_ev_next = state.soc_ev_kwh

            # 1R1C Heat Pump thermal dynamics
            thermal_viol_ch = 0.0
            if cfg.heat_pump.enabled:
                p_hp_hot = float(np.clip(action.p_hp_hot_kw, 0.0, cfg.heat_pump.p_max_kw))
                p_hp_cold = float(np.clip(action.p_hp_cold_kw, 0.0, cfg.heat_pump.p_max_kw))
                t_next = state.t_indoor_c + (dt / cfg.heat_pump.c_th_kwh_per_c) * (
                    cfg.heat_pump.cop * (p_hp_hot - p_hp_cold) - p_loss_th
                )
                dev = max(0.0, abs(t_next - t_set_c) - cfg.heat_pump.delta_t_max_c)
                thermal_viol_ch = dev * dt
            else:
                p_hp_hot, p_hp_cold = 0.0, 0.0
                t_next = state.t_indoor_c

            # Shiftable load dynamics
            shift_shortfall = 0.0
            if cfg.shiftable_load.enabled and shift_now:
                max_flex = min(cfg.shiftable_load.p_max_kw, state.shift_energy_remaining_kwh / dt)
                p_flex = float(np.clip(action.p_flex_kw, 0.0, max(0.0, max_flex)))
                shift_rem_next = max(0.0, state.shift_energy_remaining_kwh - p_flex * dt)
                next_active = bool(shift_active_arr[t + 1]) if t + 1 < n_total else False
                if not next_active and shift_rem_next > 1e-6:
                    shift_shortfall = shift_rem_next
            else:
                p_flex = 0.0
                shift_rem_next = 0.0

            # Exact electrical power balance residual
            supply = p_pv + p_d + p_gen + p_imp + p_ev_d
            demand = load_kw + p_c + p_exp + p_ev_c + p_hp_hot + p_hp_cold + p_flex
            imbalance = supply - demand
            p_plus = max(0.0, imbalance)   # excess / forced spill
            p_minus = max(0.0, -imbalance)  # shortage / unserved load

            records.append(
                {
                    "timestamp": ts,
                    "load_kw": load_kw,
                    "pv_max_kw": pv_max_kw,
                    "p_pv_kw": p_pv,
                    "p_pv_curtail_kw": max(0.0, pv_max_kw - p_pv),
                    "p_bat_charge_kw": p_c,
                    "p_bat_discharge_kw": p_d,
                    "p_bat_net_kw": p_d - p_c,
                    "soc_bat_kwh": state.soc_bat_kwh,
                    "soc_bat_next_kwh": soc_bat_next,
                    "p_gen_kw": p_gen,
                    "p_imp_kw": p_imp,
                    "p_exp_kw": p_exp,
                    "p_ev_charge_kw": p_ev_c,
                    "p_ev_discharge_kw": p_ev_d,
                    "soc_ev_kwh": soc_ev_next,
                    "ev_shortfall_kwh": ev_shortfall,
                    "p_hp_hot_kw": p_hp_hot,
                    "p_hp_cold_kw": p_hp_cold,
                    "t_indoor_c": t_next,
                    "t_set_c": t_set_c,
                    "thermal_viol_ch": thermal_viol_ch,
                    "p_flex_kw": p_flex,
                    "shift_shortfall_kwh": shift_shortfall,
                    "p_plus_kw": p_plus,
                    "p_minus_kw": p_minus,
                    "pi_imp": pi_imp,
                    "pi_exp": pi_exp,
                }
            )

            # Advance state
            state.soc_bat_kwh = soc_bat_next
            state.soc_ev_kwh = soc_ev_next
            state.t_indoor_c = t_next
            state.p_peak_so_far_kw = max(state.p_peak_so_far_kw, p_imp)
            state.shift_energy_remaining_kwh = shift_rem_next

        rec_df = pd.DataFrame(records).set_index("timestamp")
        kpis = compute_operational_kpis(rec_df, cfg)
        return SimulationResult(
            records_df=rec_df,
            kpis=kpis,
            config=cfg,
            controller_name=getattr(controller, "name", controller.__class__.__name__),
        )
