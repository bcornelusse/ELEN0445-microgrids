"""Standardized operational, financial, and forecasting KPIs."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import MicrogridConfig


def compute_operational_kpis(df: pd.DataFrame, config: MicrogridConfig) -> dict[str, float]:
    """Compute economic, energy, reliability, and comfort KPIs from simulation records."""
    dt = config.dt_hours
    energy_cost = float(((df["pi_imp"] * df["p_imp_kw"] - df["pi_exp"] * df["p_exp_kw"]) * dt).sum())
    fuel_cost = float((config.genset.fuel_cost_eur_kwh * df["p_gen_kw"] * dt).sum())
    deg_cost = float(
        (config.battery.pi_deg_eur_kwh * (df["p_bat_charge_kw"] + df["p_bat_discharge_kw"]) * dt).sum()
    )
    peak_kw = float(df["p_imp_kw"].max()) if len(df) > 0 else 0.0
    peak_charge = float(config.grid.pi_peak_eur_kw * peak_kw)
    slack_penalty = float(
        (
            config.economics.shed_penalty_eur_kwh * df["p_minus_kw"]
            + config.economics.spill_penalty_eur_kwh * df["p_plus_kw"]
        ).sum()
        * dt
    )
    ev_shortfall_kwh = float(df["ev_shortfall_kwh"].sum()) if "ev_shortfall_kwh" in df else 0.0
    thermal_viol_ch = float(df["thermal_viol_ch"].sum()) if "thermal_viol_ch" in df else 0.0
    shift_shortfall_kwh = float(df["shift_shortfall_kwh"].sum()) if "shift_shortfall_kwh" in df else 0.0

    total_opex = (
        energy_cost
        + fuel_cost
        + deg_cost
        + peak_charge
        + slack_penalty
        + config.ev.shortfall_penalty_eur_kwh * ev_shortfall_kwh
        + config.heat_pump.comfort_penalty_eur_ch * thermal_viol_ch
        + config.economics.shed_penalty_eur_kwh * shift_shortfall_kwh
    )

    pv_avail_kwh = float((df["pv_max_kw"] * dt).sum())
    pv_used_kwh = float((df["p_pv_kw"] * dt).sum())
    pv_curtail_kwh = float((df["p_pv_curtail_kw"] * dt).sum())
    export_kwh = float((df["p_exp_kw"] * dt).sum())
    self_consumed_kwh = max(0.0, pv_used_kwh - export_kwh)
    self_consumption = self_consumed_kwh / pv_avail_kwh if pv_avail_kwh > 1e-9 else 1.0

    bat_throughput_kwh = float(((df["p_bat_charge_kw"] + df["p_bat_discharge_kw"]) * dt).sum())
    cycles = (
        bat_throughput_kwh / (2.0 * config.battery.c_bat_kwh)
        if config.battery.c_bat_kwh > 1e-9
        else 0.0
    )

    co2_kg = float(
        (
            config.grid.co2_kg_kwh * df["p_imp_kw"]
            + config.genset.co2_kg_kwh * df["p_gen_kw"]
        ).sum()
        * dt
    )

    return {
        "total_opex_eur": total_opex,
        "energy_cost_eur": energy_cost,
        "fuel_cost_eur": fuel_cost,
        "degradation_cost_eur": deg_cost,
        "peak_charge_eur": peak_charge,
        "slack_penalty_eur": slack_penalty,
        "peak_import_kw": peak_kw,
        "total_import_kwh": float((df["p_imp_kw"] * dt).sum()),
        "total_export_kwh": export_kwh,
        "pv_available_kwh": pv_avail_kwh,
        "pv_used_kwh": pv_used_kwh,
        "pv_curtailment_kwh": pv_curtail_kwh,
        "self_consumption_ratio": self_consumption,
        "unserved_energy_kwh": float((df["p_minus_kw"] * dt).sum()),
        "forced_spill_kwh": float((df["p_plus_kw"] * dt).sum()),
        "battery_cycles": cycles,
        "ev_shortfall_kwh": ev_shortfall_kwh,
        "thermal_violation_ch": thermal_viol_ch,
        "shift_shortfall_kwh": shift_shortfall_kwh,
        "co2_kg": co2_kg,
    }


def compute_capex(config: MicrogridConfig) -> float:
    """Compute initial CAPEX [EUR] from MicrogridConfig."""
    pv_inv = config.pv.p_inv_max_kw if config.pv.p_inv_max_kw is not None else config.pv.c_pv_kwp
    capex = (
        config.pv.capex_eur_kwp * config.pv.c_pv_kwp
        + config.pv.inv_capex_eur_kw * pv_inv
        + config.battery.capex_eur_kwh * config.battery.c_bat_kwh
        + config.battery.inv_capex_eur_kw * config.battery.p_inv_kw
    )
    if config.genset.enabled and config.genset.p_max_kw > 0:
        capex += config.genset.capex_eur_kw * config.genset.p_max_kw
    if config.grid.connected and config.grid.p_imp_max_kw > 0:
        capex += config.grid.capex_fixed_eur + config.grid.capex_eur_kw * config.grid.p_imp_max_kw
    return float(capex)


def annuity_factor(discount_rate: float, years: int) -> float:
    """Present-value annuity factor sum_{y=1}^Y (1 + d)^(-y)."""
    if discount_rate == 0.0:
        return float(years)
    return float((1.0 - (1.0 + discount_rate) ** (-years)) / discount_rate)


def compute_npv(
    capex_eur: float,
    annual_opex_eur: float,
    discount_rate: float,
    years: int,
    replacement_pv_eur: float = 0.0,
) -> float:
    """Compute Net Present Value [EUR] = -(CAPEX + AF * Annual_OPEX + replacement_pv)."""
    af = annuity_factor(discount_rate, years)
    return float(-(capex_eur + replacement_pv_eur + af * annual_opex_eur))


def forecast_point_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    capacity: float = 1.0,
    y_baseline: np.ndarray | None = None,
) -> dict[str, float]:
    """
    Compute bias, MAE, RMSE, NMAE, NRMSE, and optional Skill Score vs persistence.
    Error convention matching opt_3_forecasting: eps = y_true - y_pred.
    """
    err = np.asarray(y_true, dtype=float) - np.asarray(y_pred, dtype=float)
    bias = float(np.mean(err))
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err ** 2)))
    cap = max(float(capacity), 1e-9)
    out = {
        "bias": bias,
        "mae": mae,
        "rmse": rmse,
        "nmae_pct": 100.0 * mae / cap,
        "nrmse_pct": 100.0 * rmse / cap,
    }
    if y_baseline is not None:
        base_rmse = float(np.sqrt(np.mean((np.asarray(y_true) - np.asarray(y_baseline)) ** 2)))
        out["skill_score_rmse"] = 1.0 - rmse / base_rmse if base_rmse > 1e-12 else 0.0
    return out


def pinball_loss(y_true: np.ndarray, y_q: np.ndarray, tau: float) -> float:
    """Average pinball (quantile) loss for quantile level tau in (0, 1)."""
    diff = np.asarray(y_true, dtype=float) - np.asarray(y_q, dtype=float)
    return float(np.mean(np.where(diff >= 0.0, tau * diff, (tau - 1.0) * diff)))


def interval_metrics(
    y_true: np.ndarray,
    q_lo: np.ndarray,
    q_hi: np.ndarray,
    alpha: float = 0.20,
    mask: np.ndarray | None = None,
) -> dict[str, float]:
    """
    Compute empirical coverage, sharpness (mean width), and Winkler score
    for a central (1 - alpha) prediction interval [q_lo, q_hi].
    """
    yt = np.asarray(y_true, dtype=float)
    lo = np.asarray(q_lo, dtype=float)
    hi = np.asarray(q_hi, dtype=float)
    if mask is not None:
        m = np.asarray(mask, dtype=bool)
        yt, lo, hi = yt[m], lo[m], hi[m]
    if len(yt) == 0:
        return {"coverage_pct": 0.0, "sharpness": 0.0, "winkler": 0.0}
    inside = (yt >= lo) & (yt <= hi)
    width = hi - lo
    winkler = width + (2.0 / alpha) * np.where(yt < lo, lo - yt, np.where(yt > hi, yt - hi, 0.0))
    return {
        "coverage_pct": 100.0 * float(np.mean(inside)),
        "sharpness": float(np.mean(width)),
        "winkler": float(np.mean(winkler)),
    }
