"""
Stage 2 Reference Solution: Point & Probabilistic Forecasting (Pyomo + HiGHS)
===========================================================================

Implements four BaseForecaster classes compatible with MicrogridSimulator:
1. NaivePersistenceForecaster    : y_hat_{t+k} = y_t.
2. SeasonalPersistenceForecaster : y_hat_{t+k} = y_{t+k - 24h}.
3. DirectARXForecaster           : Separate Ridge regression per lead time k (with optional exogenous irradiance/T).
4. RecursiveARXForecaster        : One-step-ahead ARX rolled forward recursively across k=1..H.
5. QuantilePinballForecaster     : Linear quantile regression solved via Pyomo + appsi_highs Pinball Loss LP.

Supports both synthetic causal data and real 15-min PV data (--real-data).
Outputs: module3/solutions/stage2_forecasting_evaluation.png
"""

from __future__ import annotations

import argparse
from pathlib import Path
import numpy as np
import pandas as pd
import pyomo.environ as pyo
import matplotlib.pyplot as plt

from microgrid_sim import (
    BaseForecaster,
    Forecast,
    forecast_point_metrics,
    get_highs_solver,
    interval_metrics,
    load_csv,
    load_real_pv_csv,
    pinball_loss,
    solve_pyomo_model,
)


def _diurnal_features(ts: pd.Timestamp) -> list[float]:
    h = ts.hour + ts.minute / 60.0
    ang = 2.0 * np.pi * h / 24.0
    return [
        1.0,
        np.sin(ang),
        np.cos(ang),
        np.sin(2.0 * ang),
        np.cos(2.0 * ang),
    ]


def _extract_feature_row(
    series: np.ndarray,
    timestamps: pd.DatetimeIndex,
    t: int,
    lags: tuple[int, ...] = (1, 2, 4, 8, 96),
    exog: np.ndarray | None = None,
) -> np.ndarray:
    """Strictly causal feature vector at origin t using only indices <= t."""
    feats = _diurnal_features(timestamps[t])
    for lag in lags:
        idx = max(0, t - lag + 1) if lag == 1 else max(0, t - (lag - 1))
        # lag=1 -> y[t], lag=2 -> y[t-1], ..., lag=96 -> y[t-95]
        feats.append(float(series[idx]))
    if exog is not None:
        feats.extend(exog[t].tolist())
    return np.asarray(feats, dtype=float)


class NaivePersistenceForecaster(BaseForecaster):
    """y_hat(t + k | t) = y(t)."""

    name = "Naive Persistence"

    def __init__(self, target_col: str = "pv_pu", clip_min: float = 0.0, clip_max: float = 1.0):
        self.target_col = target_col
        self.clip_min = clip_min
        self.clip_max = clip_max

    def predict(self, history_df: pd.DataFrame, horizon: int) -> Forecast:
        last_val = float(np.clip(history_df[self.target_col].iloc[-1], self.clip_min, self.clip_max))
        arr = np.full(horizon, last_val, dtype=float)
        return Forecast(
            horizon_steps=horizon,
            pv_pu=arr if self.target_col == "pv_pu" else None,
            load_kw=arr if self.target_col == "load_kw" else None,
        )


class SeasonalPersistenceForecaster(BaseForecaster):
    """y_hat(t + k | t) = y(t + k - steps_per_day)."""

    name = "Seasonal Persistence (24h)"

    def __init__(self, target_col: str = "pv_pu", steps_per_day: int = 96):
        self.target_col = target_col
        self.steps_per_day = steps_per_day

    def predict(self, history_df: pd.DataFrame, horizon: int) -> Forecast:
        vals = history_df[self.target_col].to_numpy(dtype=float)
        n = len(vals)
        preds = np.empty(horizon, dtype=float)
        for k in range(horizon):
            # k=0 corresponds to t + 1 -> lookup t + 1 - steps_per_day
            idx = n + k - self.steps_per_day
            preds[k] = vals[idx] if idx >= 0 else vals[max(0, n - 1)]
        return Forecast(
            horizon_steps=horizon,
            pv_pu=preds if self.target_col == "pv_pu" else None,
            load_kw=preds if self.target_col == "load_kw" else None,
        )


class DirectARXForecaster(BaseForecaster):
    """Direct multi-step Ridge ARX forecaster (one linear model per lead time k)."""

    name = "Direct ARX"

    def __init__(
        self,
        target_col: str = "pv_pu",
        exog_cols: tuple[str, ...] = (),
        lags: tuple[int, ...] = (1, 2, 4, 8, 96),
        horizon: int = 96,
        alpha: float = 1e-2,
        clip_min: float = 0.0,
        clip_max: float | None = 1.0,
    ):
        self.target_col = target_col
        self.exog_cols = exog_cols
        self.lags = lags
        self.horizon = horizon
        self.alpha = alpha
        self.clip_min = clip_min
        self.clip_max = clip_max
        self.weights_: dict[int, np.ndarray] = {}

    def fit(self, train_df: pd.DataFrame) -> "DirectARXForecaster":
        y = train_df[self.target_col].to_numpy(dtype=float)
        ts = train_df.index
        exog = train_df[list(self.exog_cols)].to_numpy(dtype=float) if self.exog_cols else None
        start = max(self.lags)

        # Build origin feature matrix X[t] once
        valid_end = len(y) - self.horizon
        if valid_end <= start:
            raise ValueError("Training DataFrame too short for requested lags and horizon.")
        X = np.vstack([_extract_feature_row(y, ts, t, self.lags, exog) for t in range(start, valid_end)])
        n_feat = X.shape[1]
        reg = self.alpha * np.eye(n_feat)
        reg[0, 0] = 0.0  # do not regularize intercept
        XtX_inv_Xt = np.linalg.solve(X.T @ X + reg, X.T)

        for k in range(1, self.horizon + 1):
            Y_k = y[start + k : valid_end + k]
            self.weights_[k] = XtX_inv_Xt @ Y_k
        return self

    def predict(self, history_df: pd.DataFrame, horizon: int) -> Forecast:
        y = history_df[self.target_col].to_numpy(dtype=float)
        ts = history_df.index
        exog = history_df[list(self.exog_cols)].to_numpy(dtype=float) if self.exog_cols else None
        t = len(y) - 1
        x_t = _extract_feature_row(y, ts, t, self.lags, exog)
        preds = np.empty(horizon, dtype=float)
        for k in range(1, horizon + 1):
            w = self.weights_[min(k, self.horizon)]
            preds[k - 1] = float(x_t @ w)
        preds = np.clip(preds, self.clip_min, self.clip_max)
        return Forecast(
            horizon_steps=horizon,
            pv_pu=preds if self.target_col == "pv_pu" else None,
            load_kw=preds if self.target_col == "load_kw" else None,
        )


class RecursiveARXForecaster(BaseForecaster):
    """Recursive 1-step-ahead ARX forecaster rolled forward step-by-step."""

    name = "Recursive ARX"

    def __init__(
        self,
        target_col: str = "pv_pu",
        lags: tuple[int, ...] = (1, 2, 4, 8, 96),
        alpha: float = 1e-2,
        clip_min: float = 0.0,
        clip_max: float | None = 1.0,
    ):
        self.target_col = target_col
        self.lags = lags
        self.alpha = alpha
        self.clip_min = clip_min
        self.clip_max = clip_max
        self.w_: np.ndarray | None = None

    def fit(self, train_df: pd.DataFrame) -> "RecursiveARXForecaster":
        y = train_df[self.target_col].to_numpy(dtype=float)
        ts = train_df.index
        start = max(self.lags)
        X = np.vstack([_extract_feature_row(y, ts, t, self.lags, None) for t in range(start, len(y) - 1)])
        Y_next = y[start + 1 :]
        reg = self.alpha * np.eye(X.shape[1])
        reg[0, 0] = 0.0
        self.w_ = np.linalg.solve(X.T @ X + reg, X.T @ Y_next)
        return self

    def predict(self, history_df: pd.DataFrame, horizon: int) -> Forecast:
        if self.w_ is None:
            raise RuntimeError("RecursiveARXForecaster must be fitted before predict().")
        y_hist = list(history_df[self.target_col].to_numpy(dtype=float))
        ts_last = history_df.index[-1]
        freq = history_df.index[1] - history_df.index[0] if len(history_df.index) > 1 else pd.Timedelta("15min")

        preds = np.empty(horizon, dtype=float)
        for k in range(horizon):
            ts_cur = ts_last + k * freq
            feats = _diurnal_features(ts_cur)
            t_cur = len(y_hist) - 1
            for lag in self.lags:
                idx = max(0, t_cur - (lag - 1))
                feats.append(float(y_hist[idx]))
            y_next = float(np.clip(np.asarray(feats) @ self.w_, self.clip_min, self.clip_max))
            preds[k] = y_next
            y_hist.append(y_next)

        return Forecast(
            horizon_steps=horizon,
            pv_pu=preds if self.target_col == "pv_pu" else None,
            load_kw=preds if self.target_col == "load_kw" else None,
        )


class QuantilePinballForecaster(BaseForecaster):
    """
    Probabilistic Quantile Forecaster trained via Pyomo + appsi_highs Pinball Loss LP.
    Solves: min sum_i [ tau * u_i^+ + (1 - tau) * u_i^- ]
            s.t. X_i beta + u_i^+ - u_i^- = y_i, u_i^+, u_i^- >= 0.
    """

    name = "Quantile Pinball LP (Pyomo)"

    def __init__(
        self,
        target_col: str = "pv_pu",
        quantiles: tuple[float, ...] = (0.10, 0.50, 0.90),
        lags: tuple[int, ...] = (1, 2, 4, 8, 96),
        horizon: int = 96,
        stride: int = 4,
    ):
        self.target_col = target_col
        self.quantiles = quantiles
        self.lags = lags
        self.horizon = horizon
        self.stride = stride
        self.betas_: dict[tuple[float, int], np.ndarray] = {}

    @staticmethod
    def _solve_pinball_pyomo(X: np.ndarray, y: np.ndarray, tau: float) -> np.ndarray:
        n_samples, n_features = X.shape
        m = pyo.ConcreteModel()
        m.I = range(n_samples)
        m.J = range(n_features)

        m.beta = pyo.Var(m.J, within=pyo.Reals)
        m.u_pos = pyo.Var(m.I, within=pyo.NonNegativeReals)
        m.u_neg = pyo.Var(m.I, within=pyo.NonNegativeReals)

        def _resid_rule(mod, i):
            return sum(float(X[i, j]) * mod.beta[j] for j in mod.J) + mod.u_pos[i] - mod.u_neg[i] == float(y[i])

        m.resid = pyo.Constraint(m.I, rule=_resid_rule)
        m.obj = pyo.Objective(
            expr=sum(tau * m.u_pos[i] + (1.0 - tau) * m.u_neg[i] for i in m.I),
            sense=pyo.minimize,
        )
        tc = solve_pyomo_model(m)
        if tc != pyo.TerminationCondition.optimal:
            raise RuntimeError(f"Pinball LP failed: {tc}")
        return np.array([pyo.value(m.beta[j]) for j in m.J], dtype=float)

    def fit(
        self, train_df: pd.DataFrame, lead_steps: list[int] | None = None
    ) -> "QuantilePinballForecaster":
        y = train_df[self.target_col].to_numpy(dtype=float)
        ts = train_df.index
        start = max(self.lags)
        valid_end = len(y) - self.horizon
        indices = list(range(start, valid_end, self.stride))
        X = np.vstack([_extract_feature_row(y, ts, t, self.lags, None) for t in indices])

        steps = lead_steps if lead_steps is not None else list(range(1, self.horizon + 1, 4))
        for k in steps:
            Y_k = np.array([y[t + k] for t in indices], dtype=float)
            for tau in self.quantiles:
                self.betas_[(tau, k)] = self._solve_pinball_pyomo(X, Y_k, tau)
        return self

    def predict_at_lead(self, history_df: pd.DataFrame, lead_k: int) -> dict[float, float]:
        y = history_df[self.target_col].to_numpy(dtype=float)
        ts = history_df.index
        x_t = _extract_feature_row(y, ts, len(y) - 1, self.lags, None)
        avail_ks = sorted({k for (_, k) in self.betas_.keys()})
        nearest_k = min(avail_ks, key=lambda kk: abs(kk - lead_k))
        raw = [float(np.clip(x_t @ self.betas_[(tau, nearest_k)], 0.0, 1.0)) for tau in sorted(self.quantiles)]
        raw_sorted = np.sort(raw)
        return {tau: float(val) for tau, val in zip(sorted(self.quantiles), raw_sorted)}

    def predict(self, history_df: pd.DataFrame, horizon: int) -> Forecast:
        q_dict = {tau: np.zeros(horizon, dtype=float) for tau in sorted(self.quantiles)}
        for k in range(1, horizon + 1):
            vals = self.predict_at_lead(history_df, k)
            for tau, v in vals.items():
                q_dict[tau][k - 1] = v
        median_tau = 0.50 if 0.50 in q_dict else sorted(self.quantiles)[len(self.quantiles) // 2]
        return Forecast(
            horizon_steps=horizon,
            pv_pu=q_dict[median_tau] if self.target_col == "pv_pu" else None,
            load_kw=q_dict[median_tau] if self.target_col == "load_kw" else None,
            quantiles=q_dict,
        )


def evaluate_point_forecasters(
    forecasters: list[BaseForecaster],
    full_df: pd.DataFrame,
    test_start: int,
    horizon_hours: int = 24,
    steps_per_hour: int = 4,
    target_col: str = "pv_pu",
) -> pd.DataFrame:
    """Evaluate multi-step point forecasters across lead times k = 1..24 hours."""
    y = full_df[target_col].to_numpy(dtype=float)
    n = len(full_df)
    horizon_steps = horizon_hours * steps_per_hour

    # Pre-compute predictions for test origins (every 4 steps = hourly origins for speed)
    origins = list(range(test_start, n - horizon_steps, steps_per_hour))
    preds_by_model: dict[str, np.ndarray] = {f.name: np.zeros((len(origins), horizon_hours)) for f in forecasters}
    trues = np.zeros((len(origins), horizon_hours))

    for i, t in enumerate(origins):
        hist = full_df.iloc[: t + 1]
        for h_idx in range(horizon_hours):
            lead_step = (h_idx + 1) * steps_per_hour
            trues[i, h_idx] = y[t + lead_step]
        for fc in forecasters:
            pred = fc.predict(hist, horizon_steps)
            arr = pred.pv_pu if target_col == "pv_pu" else pred.load_kw
            for h_idx in range(horizon_hours):
                preds_by_model[fc.name][i, h_idx] = arr[(h_idx + 1) * steps_per_hour - 1]

    base_arr = preds_by_model[forecasters[0].name]
    rows = []
    for fc in forecasters:
        for h_idx in range(horizon_hours):
            m = forecast_point_metrics(
                trues[:, h_idx],
                preds_by_model[fc.name][:, h_idx],
                capacity=1.0,
                y_baseline=base_arr[:, h_idx],
            )
            m["model"] = fc.name
            m["lead_hours"] = h_idx + 1
            rows.append(m)
    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Stage 2: Microgrid Forecasting & Evaluation")
    parser.add_argument("--real-data", action="store_true", help="Use real 15-min PV + irradiance + temperature data.")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent.parent
    if args.real_data:
        df = load_real_pv_csv(root / "data" / "real_pv_15min.csv").iloc[: 28 * 96]
        exog_cols = ("irradiance", "temperature")
        title_suffix = "Real PV (with Irradiance & Temp)"
    else:
        df = load_csv(root / "data" / "sample_residential_30d.csv").iloc[: 28 * 96]
        exog_cols = ()
        title_suffix = "Synthetic Causal PV"

    train_end = 21 * 96
    train_df = df.iloc[:train_end]
    horizon = 96

    fcs: list[BaseForecaster] = [
        NaivePersistenceForecaster("pv_pu"),
        SeasonalPersistenceForecaster("pv_pu", steps_per_day=96),
        DirectARXForecaster("pv_pu", exog_cols=exog_cols, horizon=horizon).fit(train_df),
        RecursiveARXForecaster("pv_pu").fit(train_df),
    ]

    eval_df = evaluate_point_forecasters(fcs, df, test_start=train_end, horizon_hours=24)

    print(f"\n=== Stage 2: Mean 1-24h PV Forecast Errors ({title_suffix}) ===")
    summary = eval_df.groupby("model")[["bias", "mae", "rmse", "nmae_pct", "nrmse_pct", "skill_score_rmse"]].mean()
    print(summary.round(4).to_string())

    # Probabilistic Quantile Pinball LP evaluation at k = 4 steps (1h ahead) and k = 24 steps (6h ahead)
    qfc = QuantilePinballForecaster("pv_pu", quantiles=(0.10, 0.50, 0.90), stride=4)
    qfc.fit(train_df, lead_steps=[4, 24])

    y_all = df["pv_pu"].to_numpy(dtype=float)
    day_mask = df["is_daylight"].to_numpy(dtype=bool)
    test_origins = list(range(train_end, len(df) - 24))
    y_true_1h = np.array([y_all[t + 4] for t in test_origins])
    day_1h = np.array([day_mask[t + 4] for t in test_origins])

    q10 = np.zeros(len(test_origins))
    q50 = np.zeros(len(test_origins))
    q90 = np.zeros(len(test_origins))
    for i, t in enumerate(test_origins):
        qs = qfc.predict_at_lead(df.iloc[: t + 1], lead_k=4)
        q10[i], q50[i], q90[i] = qs[0.10], qs[0.50], qs[0.90]

    m_24h = interval_metrics(y_true_1h, q10, q90, alpha=0.20)
    m_day = interval_metrics(y_true_1h, q10, q90, alpha=0.20, mask=day_1h)
    print("\n=== Probabilistic Quantile Evaluation (Nominal 80% PI, k=1h) ===")
    print(f"All 24h      : Coverage={m_24h['coverage_pct']:.1f}% | Width={m_24h['sharpness']:.3f} pu | Winkler={m_24h['winkler']:.3f}")
    print(f"Daylight-only: Coverage={m_day['coverage_pct']:.1f}% | Width={m_day['sharpness']:.3f} pu | Winkler={m_day['winkler']:.3f}")
    print(f"Pinball Loss : q10={pinball_loss(y_true_1h, q10, 0.10):.4f}, q50={pinball_loss(y_true_1h, q50, 0.50):.4f}, q90={pinball_loss(y_true_1h, q90, 0.90):.4f}")

    # Plot
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    ax = axes[0]
    for name, grp in eval_df.groupby("model"):
        ax.plot(grp["lead_hours"], grp["nrmse_pct"], marker="o", ms=3, lw=1.6, label=name)
    ax.set_title(f"Point Forecast NRMSE vs. Lead Time ({title_suffix})")
    ax.set_xlabel("Lead time $k$ [hours]")
    ax.set_ylabel("NRMSE [%]")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)

    ax = axes[1]
    show_n = min(192, len(test_origins))
    hours = np.arange(show_n) * 0.25
    ax.fill_between(hours, q10[:show_n], q90[:show_n], color="tab:blue", alpha=0.25, label="80% PI ($q_{10}$–$q_{90}$)")
    ax.plot(hours, q50[:show_n], "tab:blue", lw=1.4, label="Median $q_{50}$")
    ax.plot(hours, y_true_1h[:show_n], "k--", lw=1.2, label="Actual PV")
    ax.set_title("Pyomo Pinball LP 80% Predictive Interval (First 48h Test)")
    ax.set_xlabel("Test Time [hours]")
    ax.set_ylabel("Normalized PV [pu]")
    ax.grid(True, alpha=0.3)
    ax.legend(fontsize=8)

    plt.tight_layout()
    out = Path(__file__).resolve().parent / "stage2_forecasting_evaluation.png"
    plt.savefig(out, dpi=150)
    plt.close(fig)
    print(f"Saved Stage 2 figure to {out}")


if __name__ == "__main__":
    main()
