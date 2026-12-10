"""Standardized CSV loaders and causal synthetic data generators for ELEN0445 Module 3."""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd


def load_csv(path: str | Path) -> pd.DataFrame:
    """Load a standardized Module 3 CSV time series with DatetimeIndex."""
    df = pd.read_csv(path, parse_dates=["timestamp"])
    df = df.set_index("timestamp").sort_index()
    return df


def load_real_pv_csv(path: str | Path, c_pv_nominal_kwp: float | None = None) -> pd.DataFrame:
    """Load cleaned real 15-min PV, irradiance, and temperature time series."""
    df = pd.read_csv(path, parse_dates=["timestamp"]).set_index("timestamp").sort_index()
    if "pv_pu" not in df.columns and "power_output" in df.columns:
        cap = c_pv_nominal_kwp or max(float(df["power_output"].quantile(0.999)), 1e-6)
        df["pv_pu"] = (df["power_output"] / cap).clip(0.0, 1.0)
    if "is_daylight" not in df.columns:
        df["is_daylight"] = df["pv_pu"] > 0.01
    return df


def load_hw4_csv(
    path: str | Path,
    yearly_kwh: float = 4500.0,
    yearly_km: float = 12000.0,
) -> pd.DataFrame:
    """Load the HW4 semicolon-delimited residential dataset into standard schema."""
    raw = pd.read_csv(path, delimiter=";", parse_dates=["DateTime"]).set_index("DateTime").sort_index()
    out = pd.DataFrame(index=raw.index)
    out.index.name = "timestamp"
    out["load_kw"] = raw["Load"].clip(lower=0.0) * yearly_kwh
    out["pv_pu"] = raw["PV"].clip(lower=0.0)
    ev_raw = raw["EV"].to_numpy(dtype=float)
    out["ev_connected"] = (ev_raw > 0).astype(int)
    trip_kwh = np.zeros(len(raw), dtype=float)
    for t in range(len(raw)):
        if ev_raw[t] > 0 and (t == 0 or ev_raw[t - 1] == 0):
            trip_kwh[t] = (ev_raw[t] * yearly_km) / 5e6
    out["ev_trip_kwh"] = trip_kwh
    out["p_loss_th"] = raw["P_loss"].astype(float)
    out["t_set_c"] = raw["T_set"].astype(float)
    out["is_daylight"] = out["pv_pu"] > 0.01
    return out


def generate_tou_tariffs(
    timestamps: pd.DatetimeIndex,
    peak_price: float = 0.35,
    offpeak_price: float = 0.14,
    export_price: float = 0.05,
) -> tuple[np.ndarray, np.ndarray]:
    """Generate Belgian-style Time-of-Use (TOU) import and export tariffs [EUR/kWh]."""
    hours = timestamps.hour + timestamps.minute / 60.0
    is_peak = (hours >= 7.0) & (hours < 22.0)
    pi_imp = np.where(is_peak, peak_price, offpeak_price)
    pi_exp = np.full(len(timestamps), export_price, dtype=float)
    return pi_imp, pi_exp


def generate_synthetic_dataset(
    n_days: int = 30,
    dt_minutes: int = 15,
    seed: int = 42,
    start: str = "2025-05-01 00:00:00",
    peak_price: float = 0.35,
    offpeak_price: float = 0.14,
    export_price: float = 0.05,
) -> pd.DataFrame:
    """
    Generate a strictly causal synthetic 15-min residential microgrid dataset.

    Unlike two-sided moving-average filters, both cloud attenuation and load
    residuals use strictly causal AR(1) recursion so future realizations never
    leak into past features or train/test splits.
    """
    rng_pv = np.random.default_rng(seed)
    rng_load = np.random.default_rng(seed + 1)
    rng_ev = np.random.default_rng(seed + 2)
    steps_per_day = int(24 * 60 // dt_minutes)
    total_steps = n_days * steps_per_day
    dt_hours = dt_minutes / 60.0

    timestamps = pd.date_range(start=start, periods=total_steps, freq=f"{dt_minutes}min")
    hours = timestamps.hour + timestamps.minute / 60.0

    # Clear-sky PV envelope (06:00 to 20:00)
    clear_sky = np.maximum(0.0, np.sin(np.pi * (hours - 6.0) / 14.0)) ** 1.3
    clear_sky = np.where((hours >= 6.0) & (hours <= 20.0), clear_sky, 0.0)

    # Strictly causal AR(1) cloud attenuation process in [0.25, 1.0]
    cloud = np.empty(total_steps, dtype=float)
    c_val = 0.85
    phi_c = 0.92
    for t in range(total_steps):
        c_val = 0.80 + phi_c * (c_val - 0.80) + float(rng_pv.normal(0.0, 0.07))
        c_val = float(np.clip(c_val, 0.25, 1.0))
        cloud[t] = c_val

    pv_pu = np.clip(clear_sky * cloud, 0.0, 1.0)
    irradiance = pv_pu * 1000.0

    # Residential load: bimodal diurnal baseline + strictly causal AR(1) noise
    base_load = 0.65
    morning = 1.6 * np.exp(-0.5 * ((hours - 8.0) / 1.5) ** 2)
    evening = 2.8 * np.exp(-0.5 * ((hours - 19.5) / 2.2) ** 2)
    midday = 0.45 * np.exp(-0.5 * ((hours - 12.5) / 1.0) ** 2)
    load_det = base_load + morning + evening + midday

    eps_l = np.empty(total_steps, dtype=float)
    l_prev = 0.0
    for t in range(total_steps):
        l_prev = 0.70 * l_prev + float(rng_load.normal(0.0, 0.22))
        spike = float(rng_load.uniform(0.6, 1.6)) if rng_load.random() < 0.03 else 0.0
        eps_l[t] = l_prev + spike
    load_kw = np.clip(load_det + eps_l, 0.25, 9.0)

    # Synthetic ambient temperature & 1R1C building thermal loss [kW_th]
    t_amb = 11.0 + 5.0 * np.sin(2 * np.pi * (hours - 9.0) / 24.0)
    t_set_c = np.where((hours >= 6.5) & (hours < 22.5), 20.5, 17.5)
    p_loss_th = np.maximum(0.0, 0.14 * (t_set_c - t_amb))  # ~1.0-1.6 kW_th

    # EV home schedule: connected overnight 18:00 -> 07:30, daily commute ~10 kWh
    ev_connected = ((hours >= 18.0) | (hours < 7.5)).astype(int)
    ev_trip_kwh = np.zeros(total_steps, dtype=float)
    for t in range(total_steps):
        if ev_connected[t] == 1 and (t == 0 or ev_connected[t - 1] == 0):
            ev_trip_kwh[t] = float(np.clip(10.0 + rng_ev.normal(0.0, 2.0), 4.0, 22.0))

    pi_imp, pi_exp = generate_tou_tariffs(timestamps, peak_price, offpeak_price, export_price)

    df = pd.DataFrame(
        {
            "load_kw": load_kw,
            "pv_pu": pv_pu,
            "pi_imp": pi_imp,
            "pi_exp": pi_exp,
            "irradiance": irradiance,
            "temperature": t_amb,
            "ev_connected": ev_connected,
            "ev_trip_kwh": ev_trip_kwh,
            "p_loss_th": p_loss_th,
            "t_set_c": t_set_c,
            "is_daylight": pv_pu > 0.01,
            "step_hours": np.full(total_steps, dt_hours),
        },
        index=timestamps,
    )
    df.index.name = "timestamp"
    return df


def generate_representative_days(dt_minutes: int = 15) -> dict:
    """
    Generate 4 seasonal representative days (summing to 365 days/year)
    with matching load_kw and pv_pu profiles for Stage 4 investment sizing.
    """
    steps = int(24 * 60 // dt_minutes)
    hours = np.arange(steps) * (dt_minutes / 60.0)

    def _pv_shape(peak_pu: float, sunrise: float, sunset: float) -> np.ndarray:
        span = sunset - sunrise
        raw = np.maximum(0.0, np.sin(np.pi * (hours - sunrise) / span)) ** 1.3
        return np.where((hours >= sunrise) & (hours <= sunset), peak_pu * raw, 0.0)

    load_summer = np.clip(
        0.55
        + 1.3 * np.exp(-0.5 * ((hours - 8.0) / 1.5) ** 2)
        + 2.4 * np.exp(-0.5 * ((hours - 20.0) / 2.2) ** 2),
        0.3,
        None,
    )
    load_winter = np.clip(
        0.85
        + 1.8 * np.exp(-0.5 * ((hours - 8.0) / 1.5) ** 2)
        + 3.3 * np.exp(-0.5 * ((hours - 19.0) / 2.3) ** 2),
        0.4,
        None,
    )

    days = {
        "summer_sunny": {
            "pv_pu": _pv_shape(0.92, 5.5, 20.5),
            "load_kw": load_summer,
            "weight": 120.0,
        },
        "summer_cloudy": {
            "pv_pu": _pv_shape(0.32, 6.0, 20.0),
            "load_kw": load_summer * 1.05,
            "weight": 60.0,
        },
        "winter_sunny": {
            "pv_pu": _pv_shape(0.48, 8.0, 16.5),
            "load_kw": load_winter,
            "weight": 65.0,
        },
        "winter_cloudy": {
            "pv_pu": _pv_shape(0.14, 8.5, 16.0),
            "load_kw": load_winter * 1.15,
            "weight": 120.0,
        },
    }
    return {
        "time_hours": hours,
        "days": days,
        "weights": {k: v["weight"] for k, v in days.items()},
        "resolution_min": dt_minutes,
        "steps_per_day": steps,
        "dt_hours": dt_minutes / 60.0,
    }
