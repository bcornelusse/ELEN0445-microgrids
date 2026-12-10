"""Tests for MicrogridSimulator causal physics, bounds, EV, and 1R1C thermal dynamics."""

from pathlib import Path
import numpy as np

from microgrid_sim import (
    Action,
    BaseController,
    MicrogridConfig,
    MicrogridSimulator,
    Observation,
    load_csv,
)

ROOT = Path(__file__).resolve().parent.parent


class _DummyController(BaseController):
    name = "Dummy"

    def __init__(self):
        self.observed_actions = []

    def act(self, obs: Observation, forecast=None) -> Action:
        # Try pushing excessive power to verify simulator physical clamping & causality
        self.observed_actions.append((obs.step, obs.load_kw, len(obs.history_df)))
        return Action(
            p_pv_kw=obs.pv_max_kw,
            p_bat_charge_kw=1.0,
            p_bat_discharge_kw=0.0,
            p_imp_kw=obs.load_kw + 1.0,
            p_hp_hot_kw=2.0 if self.config.heat_pump.enabled else 0.0,
            p_ev_charge_kw=3.0 if obs.ev_connected else 0.0,
        )


def test_simulator_strict_zero_future_leakage():
    cfg = MicrogridConfig.from_yaml(ROOT / "configs" / "residential_tou.yaml")
    df1 = load_csv(ROOT / "data" / "sample_residential_30d.csv").iloc[:96].copy()
    df2 = df1.copy()
    # Wildly perturb future steps t >= 40
    df2.iloc[40:, df2.columns.get_loc("load_kw")] = 99.0
    df2.iloc[40:, df2.columns.get_loc("pv_pu")] = 1.0

    r1 = MicrogridSimulator(cfg, df1).run(_DummyController(), end_step=40)
    r2 = MicrogridSimulator(cfg, df2).run(_DummyController(), end_step=40)
    assert r1.records_df.equals(r2.records_df)


def test_simulator_power_balance_and_bounds():
    cfg = MicrogridConfig.from_yaml(ROOT / "configs" / "residential_full_hw4.yaml")
    df = load_csv(ROOT / "data" / "sample_residential_30d.csv").iloc[:96].copy()
    res = MicrogridSimulator(cfg, df).run(_DummyController())
    rec = res.records_df

    # Exact power balance check at every step
    supply = rec["p_pv_kw"] + rec["p_bat_discharge_kw"] + rec["p_gen_kw"] + rec["p_imp_kw"] + rec["p_ev_discharge_kw"] + rec["p_minus_kw"]
    demand = rec["load_kw"] + rec["p_bat_charge_kw"] + rec["p_exp_kw"] + rec["p_ev_charge_kw"] + rec["p_hp_hot_kw"] + rec["p_hp_cold_kw"] + rec["p_flex_kw"] + rec["p_plus_kw"]
    np.testing.assert_allclose(supply.to_numpy(), demand.to_numpy(), atol=1e-9)

    # Battery SoC bounds
    assert (rec["soc_bat_next_kwh"] >= cfg.battery.soc_min_kwh - 1e-9).all()
    assert (rec["soc_bat_next_kwh"] <= cfg.battery.soc_max_kwh + 1e-9).all()

    # EV bounds
    assert (rec["soc_ev_kwh"] >= cfg.ev.soc_min_frac * cfg.ev.c_ev_kwh - 1e-9).all()
    assert (rec["soc_ev_kwh"] <= cfg.ev.soc_max_frac * cfg.ev.c_ev_kwh + 1e-9).all()
