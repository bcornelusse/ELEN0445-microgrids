"""Tests for YAML microgrid configs and causal/real CSV data loaders."""

from pathlib import Path
import numpy as np

from microgrid_sim import (
    MicrogridConfig,
    generate_representative_days,
    generate_synthetic_dataset,
    load_csv,
    load_real_pv_csv,
)

ROOT = Path(__file__).resolve().parent.parent


def test_yaml_configs_load_and_roundtrip(tmp_path):
    for name in ["offgrid_island.yaml", "residential_tou.yaml", "residential_full_hw4.yaml"]:
        cfg = MicrogridConfig.from_yaml(ROOT / "configs" / name)
        out_path = tmp_path / name
        cfg.to_yaml(out_path)
        reloaded = MicrogridConfig.from_yaml(out_path)
        assert reloaded.to_dict() == cfg.to_dict()


def test_csv_datasets_present_and_valid():
    df_syn = load_csv(ROOT / "data" / "sample_residential_30d.csv")
    assert len(df_syn) == 30 * 96
    assert {"load_kw", "pv_pu", "pi_imp", "pi_exp", "ev_connected", "p_loss_th", "t_set_c"}.issubset(df_syn.columns)
    assert (df_syn["pv_pu"] >= 0.0).all() and (df_syn["pv_pu"] <= 1.0).all()

    df_real = load_real_pv_csv(ROOT / "data" / "real_pv_15min.csv")
    assert len(df_real) > 14000
    assert {"pv_pu", "irradiance", "temperature", "is_daylight"}.issubset(df_real.columns)
    assert (df_real["pv_pu"] >= 0.0).all() and (df_real["pv_pu"] <= 1.0).all()


def test_synthetic_generator_is_causal():
    df_short = generate_synthetic_dataset(n_days=21, dt_minutes=15, seed=42)
    df_long = generate_synthetic_dataset(n_days=28, dt_minutes=15, seed=42)
    # First 21 days must be bit-for-bit identical regardless of whether future days exist
    np.testing.assert_allclose(df_short["pv_pu"].to_numpy(), df_long["pv_pu"].iloc[: len(df_short)].to_numpy())
    np.testing.assert_allclose(df_short["load_kw"].to_numpy(), df_long["load_kw"].iloc[: len(df_short)].to_numpy())


def test_representative_days_sum_to_365():
    rep = generate_representative_days(15)
    assert abs(sum(rep["weights"].values()) - 365.0) < 1e-9
    assert rep["steps_per_day"] == 96
