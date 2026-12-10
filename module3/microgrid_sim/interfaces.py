"""Abstract base classes for controllers, forecasters, and sizers + HiGHS helper."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any
import pandas as pd
import pyomo.environ as pyo

from .config import MicrogridConfig
from .models import Action, Forecast, Observation


def get_highs_solver() -> Any:
    """Return a Pyomo APPSI HiGHS solver instance with clear diagnostics."""
    solver = pyo.SolverFactory("appsi_highs")
    if solver is None or not solver.available():
        raise RuntimeError(
            "Pyomo solver 'appsi_highs' is not available. "
            "Install 'pyomo' and 'highspy' (pip install pyomo highspy)."
        )
    return solver


def solve_pyomo_model(model: pyo.ConcreteModel) -> pyo.TerminationCondition:
    """
    Solve a Pyomo model with appsi_highs safely (load_solutions=False),
    loading variable values only when optimal, and returning termination_condition.
    """
    solver = get_highs_solver()
    res = solver.solve(model, load_solutions=False)
    tc = res.solver.termination_condition
    if tc == pyo.TerminationCondition.optimal:
        model.solutions.load_from(res)
    return tc


class BaseController(ABC):
    """Abstract interface for real-time and MPC microgrid controllers."""

    name: str = "BaseController"

    def reset(self, config: MicrogridConfig) -> None:
        """Reset internal controller state before a simulation run."""
        self.config = config

    @abstractmethod
    def act(self, obs: Observation, forecast: Forecast | None = None) -> Action:
        """Compute control action given current causal observation and optional forecast."""


class BaseForecaster(ABC):
    """Abstract interface for point and probabilistic microgrid forecasters."""

    name: str = "BaseForecaster"

    def fit(self, train_df: pd.DataFrame) -> "BaseForecaster":
        """Fit model parameters on historical training data (no test leakage)."""
        return self

    @abstractmethod
    def predict(self, history_df: pd.DataFrame, horizon: int) -> Forecast:
        """Produce a multi-step forecast using only observations up to history_df[-1]."""


class BaseSizer(ABC):
    """Abstract interface for long-term microgrid asset sizing."""

    name: str = "BaseSizer"

    @abstractmethod
    def size(
        self, config_template: MicrogridConfig, data_df: pd.DataFrame
    ) -> tuple[MicrogridConfig, dict[str, Any]]:
        """Return an optimally sized MicrogridConfig and sizing summary diagnostics."""
