"""Core state, observation, action, forecast, and result data models."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
import pandas as pd
import numpy as np


@dataclass
class MicrogridState:
    """Physical internal state of the microgrid at the beginning of step t."""
    soc_bat_kwh: float
    soc_ev_kwh: float = 0.0
    t_indoor_c: float = 20.0
    p_peak_so_far_kw: float = 0.0
    shift_energy_remaining_kwh: float = 0.0


@dataclass
class Observation:
    """Strictly causal observation delivered to a controller at step t."""
    step: int
    timestamp: pd.Timestamp
    state: MicrogridState
    load_kw: float
    pv_max_kw: float
    pi_imp: float
    pi_exp: float
    ev_connected: bool = False
    ev_arriving: bool = False
    ev_departing: bool = False
    p_loss_th_kw: float = 0.0
    t_set_c: float = 20.0
    shift_active: bool = False
    shift_steps_remaining: int = 0
    history_df: pd.DataFrame = field(default_factory=pd.DataFrame)


@dataclass
class Action:
    """Control action returned by a controller for step t (all powers in kW >= 0)."""
    p_pv_kw: float = 0.0
    p_bat_charge_kw: float = 0.0
    p_bat_discharge_kw: float = 0.0
    p_gen_kw: float = 0.0
    p_imp_kw: float = 0.0
    p_exp_kw: float = 0.0
    p_ev_charge_kw: float = 0.0
    p_ev_discharge_kw: float = 0.0
    p_hp_hot_kw: float = 0.0
    p_hp_cold_kw: float = 0.0
    p_flex_kw: float = 0.0


@dataclass
class Forecast:
    """Multi-step forecast produced at step t for horizon [t, t + horizon_steps)."""
    horizon_steps: int
    pv_pu: np.ndarray | None = None
    pv_kw: np.ndarray | None = None
    load_kw: np.ndarray | None = None
    pi_imp: np.ndarray | None = None
    pi_exp: np.ndarray | None = None
    quantiles: dict[float, np.ndarray] | None = None


@dataclass
class SimulationResult:
    """Container for simulated time series, KPIs, and configuration."""
    records_df: pd.DataFrame
    kpis: dict[str, float]
    config: Any
    controller_name: str = ""
