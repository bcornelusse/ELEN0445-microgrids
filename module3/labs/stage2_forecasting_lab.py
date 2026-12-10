"""
Stage 2 Student Lab: Point & Probabilistic Forecasting (Pyomo + HiGHS)
======================================================================

Goal: Implement:
1. StudentDirectARXForecaster     : Multi-step Ridge regression (no data leakage).
2. StudentQuantilePinballForecaster: Linear quantile regression via Pyomo + appsi_highs Pinball Loss LP.
"""

from __future__ import annotations

from pathlib import Path
import numpy as np
import pandas as pd
import pyomo.environ as pyo

from microgrid_sim import (
    BaseForecaster,
    Forecast,
    forecast_point_metrics,
    interval_metrics,
    load_csv,
    solve_pyomo_model,
)


class StudentDirectARXForecaster(BaseForecaster):
    """Direct multi-step Ridge regression forecaster."""

    name = "Student Direct ARX"

    def __init__(self, target_col: str = "pv_pu", horizon: int = 96, alpha: float = 1e-2):
        self.target_col = target_col
        self.horizon = horizon
        self.alpha = alpha
        self.weights_: dict[int, np.ndarray] = {}

    def fit(self, train_df: pd.DataFrame) -> "StudentDirectARXForecaster":
        # TODO: Build strictly causal diurnal + lagged features X[t] and solve Ridge regression
        #       for each lead time k in 1..self.horizon.
        raise NotImplementedError("Implement StudentDirectARXForecaster.fit()")

    def predict(self, history_df: pd.DataFrame, horizon: int) -> Forecast:
        # TODO: Extract feature vector from history_df.iloc[-1] and return Forecast.
        raise NotImplementedError("Implement StudentDirectARXForecaster.predict()")


class StudentQuantilePinballForecaster(BaseForecaster):
    """Quantile regression via Pyomo Pinball Loss LP."""

    name = "Student Pinball LP"

    def __init__(self, target_col: str = "pv_pu", quantiles: tuple[float, ...] = (0.10, 0.50, 0.90)):
        self.target_col = target_col
        self.quantiles = quantiles
        self.betas_: dict[tuple[float, int], np.ndarray] = {}

    @staticmethod
    def solve_pinball_lp(X: np.ndarray, y: np.ndarray, tau: float) -> np.ndarray:
        """
        Solve: min sum_i [tau * u_pos[i] + (1 - tau) * u_neg[i]]
               s.t. X[i] @ beta + u_pos[i] - u_neg[i] == y[i], u_pos, u_neg >= 0.
        """
        # TODO: Formulate in Pyomo and solve with solve_pyomo_model(m).
        raise NotImplementedError("Implement solve_pinball_lp()")

    def fit(self, train_df: pd.DataFrame) -> "StudentQuantilePinballForecaster":
        raise NotImplementedError("Implement fit()")

    def predict(self, history_df: pd.DataFrame, horizon: int) -> Forecast:
        raise NotImplementedError("Implement predict()")


def run_lab() -> None:
    root = Path(__file__).resolve().parent.parent
    df = load_csv(root / "data" / "sample_residential_30d.csv").iloc[: 28 * 96]
    train_df = df.iloc[: 21 * 96]
    fc = StudentDirectARXForecaster("pv_pu", horizon=96).fit(train_df)
    pred = fc.predict(train_df, horizon=96)
    m = forecast_point_metrics(df["pv_pu"].iloc[21 * 96 : 22 * 96].to_numpy(), pred.pv_pu)
    print("Stage 2 Lab 24h RMSE:", round(m["rmse"], 4))


if __name__ == "__main__":
    run_lab()
