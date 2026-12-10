"""
Stage 4 Student Lab: Optimal Asset Sizing & Out-of-Sample Validation (Pyomo + HiGHS)
====================================================================================

Goal: Implement StudentMicrogridSizer (20-year NPV LP over weighted representative days)
and validate the sized MicrogridConfig inside MicrogridSimulator.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
import pandas as pd
import pyomo.environ as pyo

from microgrid_sim import (
    BaseSizer,
    MicrogridConfig,
    annuity_factor,
    generate_representative_days,
    solve_pyomo_model,
)


class StudentMicrogridSizer(BaseSizer):
    """20-year NPV optimal sizing LP in Pyomo + appsi_highs."""

    name = "Student Sizer"

    def size(
        self,
        config_template: MicrogridConfig,
        data_df: pd.DataFrame | None = None,
    ) -> tuple[MicrogridConfig, dict[str, Any]]:
        rep = generate_representative_days(config_template.economics.dt_minutes)
        af = annuity_factor(
            config_template.economics.discount_rate,
            config_template.economics.horizon_years,
        )
        # TODO: Define decision variables (C_pv, C_bat, P_inv_bat, P_gen, P_grid)
        #       and operational variables across representative days d in rep["days"],
        #       enforce cyclical SoC and C-rate bounds, minimize CAPEX + af * Annual_OPEX,
        #       and return (sized_config, summary_dict).
        raise NotImplementedError("Implement StudentMicrogridSizer.size()")


def run_lab() -> None:
    root = Path(__file__).resolve().parent.parent
    cfg = MicrogridConfig.from_yaml(root / "configs" / "offgrid_island.yaml")
    sizer = StudentMicrogridSizer()
    sized_cfg, info = sizer.size(cfg)
    print("Stage 4 Lab Optimal Sizes:", info)


if __name__ == "__main__":
    run_lab()
