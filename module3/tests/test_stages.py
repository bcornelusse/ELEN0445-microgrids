"""Automated invariant tests for all 4 Module 3 reference stages."""

from copy import deepcopy
from pathlib import Path
import sys
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "solutions"))

from microgrid_sim import (
    MicrogridConfig,
    MicrogridSimulator,
    annuity_factor,
    compute_npv,
    forecast_point_metrics,
    generate_representative_days,
    interval_metrics,
    load_csv,
    pinball_loss,
)
from stage1_realtime_control import (
    RBCController,
    RealtimeLPController,
    SlackRealtimeLPController,
)
from stage2_forecasting import (
    DirectARXForecaster,
    NaivePersistenceForecaster,
    QuantilePinballForecaster,
    RecursiveARXForecaster,
    evaluate_point_forecasters,
)
from stage3_planning_mpc import (
    DualForecaster,
    OpenLoopController,
    PyomoHorizonPlanner,
    RecedingHorizonMPCController,
    UnmanagedController,
)
from stage4_sizing import PyomoMicrogridSizer


def test_stage1_rbc_equals_slack_lp_and_prob1_infeasible():
    cfg = MicrogridConfig.from_yaml(ROOT / "configs" / "offgrid_island.yaml")
    df = load_csv(ROOT / "data" / "sample_residential_30d.csv").iloc[:96].copy()
    df.loc[df.index.hour == 18, "load_kw"] = 10.5

    sim = MicrogridSimulator(cfg, df)
    with pytest.raises(ValueError, match="infeasible"):
        sim.run(RealtimeLPController())

    res_rbc = sim.run(RBCController())
    res_lp = sim.run(SlackRealtimeLPController())
    assert abs(res_rbc.kpis["total_opex_eur"] - res_lp.kpis["total_opex_eur"]) < 1e-4
    assert abs(res_rbc.kpis["pv_curtailment_kwh"] - res_lp.kpis["pv_curtailment_kwh"]) < 1e-4
    assert res_lp.kpis["unserved_energy_kwh"] > 0.0
    assert res_lp.kpis["pv_curtailment_kwh"] > 0.0


def test_stage2_forecasting_accuracy_and_pinball_lp():
    df = load_csv(ROOT / "data" / "sample_residential_30d.csv").iloc[: 28 * 96]
    train_df = df.iloc[: 21 * 96]

    fcs = [
        NaivePersistenceForecaster("pv_pu"),
        DirectARXForecaster("pv_pu", horizon=96).fit(train_df),
        RecursiveARXForecaster("pv_pu").fit(train_df),
    ]
    eval_df = evaluate_point_forecasters(fcs, df, test_start=21 * 96, horizon_hours=24)
    mean_rmse = eval_df.groupby("model")["rmse"].mean()
    assert mean_rmse["Direct ARX"] < 0.3 * mean_rmse["Naive Persistence"]
    assert mean_rmse["Recursive ARX"] < 0.3 * mean_rmse["Naive Persistence"]

    # Pinball LP optimality & daylight calibration
    qfc = QuantilePinballForecaster("pv_pu", quantiles=(0.10, 0.50, 0.90), stride=4)
    qfc.fit(train_df, lead_steps=[4])

    # Analytical optimality check: constant-only Pinball LP recovers empirical quantile
    rng = np.random.default_rng(7)
    y_toy = rng.uniform(0.0, 10.0, size=200)
    X_toy = np.ones((200, 1))
    b90 = qfc._solve_pinball_pyomo(X_toy, y_toy, 0.90)[0]
    assert abs(b90 - np.quantile(y_toy, 0.90)) < 0.15

    # Daylight interval coverage check
    test_origins = list(range(21 * 96, len(df) - 4, 2))
    y_true = np.array([df["pv_pu"].iloc[t + 4] for t in test_origins])
    mask = np.array([df["is_daylight"].iloc[t + 4] for t in test_origins])
    preds = [qfc.predict_at_lead(df.iloc[: t + 1], 4) for t in test_origins]
    q10 = np.array([p[0.10] for p in preds])
    q90 = np.array([p[0.90] for p in preds])
    im = interval_metrics(y_true, q10, q90, mask=mask)
    assert 65.0 <= im["coverage_pct"] <= 95.0
    assert pinball_loss(y_true, q10, 0.10) >= 0.0


def test_stage3_mpc_beats_unmanaged_and_openloop_without_midday_lockin():
    cfg = MicrogridConfig.from_yaml(ROOT / "configs" / "residential_tou.yaml")
    df = load_csv(ROOT / "data" / "sample_residential_30d.csv")
    train_df = df.iloc[: 21 * 96]
    test_start, test_end = 21 * 96 + 32, 23 * 96 + 32

    fc = DualForecaster(
        DirectARXForecaster("pv_pu", horizon=96).fit(train_df),
        DirectARXForecaster("load_kw", horizon=96, clip_min=0.1, clip_max=None).fit(train_df),
    )
    sim = MicrogridSimulator(cfg, df)
    res_unm = sim.run(UnmanagedController(), start_step=test_start, end_step=test_end)
    res_ol = sim.run(OpenLoopController(96), forecaster=fc, forecast_horizon=96, start_step=test_start, end_step=test_end)
    res_mpc = sim.run(RecedingHorizonMPCController(96, replan_every=2), forecaster=fc, forecast_horizon=96, start_step=test_start, end_step=test_end)

    assert res_mpc.kpis["unserved_energy_kwh"] < 1e-9
    assert res_mpc.kpis["shift_shortfall_kwh"] < 1e-9
    assert res_mpc.kpis["total_opex_eur"] < res_unm.kpis["total_opex_eur"]
    assert res_mpc.kpis["total_opex_eur"] <= res_ol.kpis["total_opex_eur"] + 1e-6


def test_stage3_hw4_ev_and_heat_pump_lp():
    cfg = MicrogridConfig.from_yaml(ROOT / "configs" / "residential_full_hw4.yaml")
    df = load_csv(ROOT / "data" / "sample_residential_30d.csv").iloc[:96]
    plan = PyomoHorizonPlanner.solve(
        cfg,
        pv_max=df["pv_pu"].to_numpy() * cfg.pv.c_pv_kwp,
        load=df["load_kw"].to_numpy(),
        pi_imp=df["pi_imp"].to_numpy(),
        pi_exp=df["pi_exp"].to_numpy(),
        s_bat_init=cfg.battery.soc_init_kwh,
        s_bat_terminal_min=cfg.battery.soc_init_kwh,
        ev_connected=df["ev_connected"].to_numpy(dtype=bool),
        ev_soc_init=0.5 * cfg.ev.c_ev_kwh,
        t_indoor_init=cfg.heat_pump.t_init_c,
        p_loss_th=df["p_loss_th"].to_numpy(),
        t_set=df["t_set_c"].to_numpy(),
    )
    assert plan["p_hp_hot"].sum() > 0.0
    assert plan["p_ev_c"].sum() > 0.0


def test_stage4_sizing_npv_and_out_of_sample_validation():
    base_cfg = MicrogridConfig.from_yaml(ROOT / "configs" / "offgrid_island.yaml")
    rep = generate_representative_days(base_cfg.economics.dt_minutes)

    # Discount 0% annuity factor == 20
    assert abs(annuity_factor(0.0, 20) - 20.0) < 1e-9
    assert abs(compute_npv(1000.0, 100.0, 0.0, 20) - (-3000.0)) < 1e-9

    # Scenario B: export=0.20 yields positive NPV
    cfg_b = deepcopy(base_cfg)
    cfg_b.economics.discount_rate = 0.0
    cfg_b.grid.pi_exp_eur_kwh = 0.20
    _, info_b = PyomoMicrogridSizer(allow_grid=True).size(cfg_b, rep_days=rep)
    assert info_b["NPV_eur"] > 0.0

    # Scenario C out-of-sample simulation
    cfg_c = deepcopy(base_cfg)
    cfg_c.economics.discount_rate = 0.05
    cfg_c.grid.pi_exp_eur_kwh = 0.10
    sized_c, _ = PyomoMicrogridSizer(allow_grid=True).size(cfg_c, rep_days=rep)

    df = load_csv(ROOT / "data" / "sample_residential_30d.csv")
    train_df = df.iloc[: 21 * 96]
    fc = DualForecaster(
        DirectARXForecaster("pv_pu", horizon=96).fit(train_df),
        DirectARXForecaster("load_kw", horizon=96, clip_min=0.1, clip_max=None).fit(train_df),
    )
    val = MicrogridSimulator(sized_c, df).run(
        RecedingHorizonMPCController(96, replan_every=4),
        forecaster=fc,
        forecast_horizon=96,
        start_step=21 * 96,
        end_step=22 * 96,
    )
    assert val.kpis["unserved_energy_kwh"] < 1e-9
