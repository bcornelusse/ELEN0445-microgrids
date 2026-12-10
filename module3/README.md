# ELEN0445 — Module 3: Microgrid Forecasting, Optimization, Planning & Sizing (Self-Standing)

This directory is a **self-contained, standalone course module** on microgrid forecasting, real-time dispatch, operational planning (MPC), and long-term investment sizing. It is designed so that both **ELEN0445 students** and **independent cohorts** (without prior power electronics / Module 1–2 background) can install it, learn the theory, and progressively build and validate controllers, forecasters, planners, and sizers inside a unified causal **`MicrogridSimulator`**.

All optimization problems use **Pyomo** with the open-source **HiGHS** solver (`appsi_highs` via `highspy`) — zero commercial licenses required.

---

## 📁 Directory Structure

```text
module3/
├── README.md                           # This standalone guide
├── pyproject.toml & requirements.txt   # Dependencies (Pyomo, highspy, pandas, scipy, jupyter, pytest)
├── microgrid_sim/                      # Causal physics simulation engine & KPIs
│   ├── config.py                       # MicrogridConfig YAML/JSON loader
│   ├── data.py                         # Causal synthetic generator, real PV CSV & HW4 loaders
│   ├── models.py                       # Observation, Action, Forecast, SimulationResult
│   ├── interfaces.py                   # BaseController, BaseForecaster, BaseSizer, solve_pyomo_model
│   ├── simulator.py                    # Causal discrete-time microgrid simulator
│   ├── metrics.py                      # OPEX, NPV, Peak, Curtailment, CO2, Forecast & Pinball KPIs
│   └── plotting.py                     # Standardized dispatch & diagnostic plots
├── configs/                            # Microgrid specifications (YAML)
│   ├── offgrid_island.yaml             # Off-grid PV + Battery + Genset (Stages 1 & 4)
│   ├── residential_tou.yaml            # Grid-tied PV + Battery + TOU + Peak + Shiftable Load (Stage 3)
│   └── residential_full_hw4.yaml       # Full residential: EV + 1R1C Heat Pump + Genset + Grid
├── data/                               # Standardized 15-min CSV datasets
│   ├── real_pv_15min.csv               # 14,977 rows of real PV, irradiance, temperature
│   └── sample_residential_30d.csv      # 30-day causal residential time series (2,880 rows)
├── labs/                               # Progressive student labs (.ipynb notebooks & .py skeletons)
│   ├── 01_realtime_control.ipynb       & stage1_realtime_control_lab.py
│   ├── 02_forecasting.ipynb            & stage2_forecasting_lab.py
│   ├── 03_planning_and_mpc.ipynb       & stage3_planning_mpc_lab.py
│   └── 04_optimal_sizing.ipynb         & stage4_sizing_lab.py
├── solutions/                          # Complete Pyomo + HiGHS reference implementations
│   ├── stage1_realtime_control.py
│   ├── stage2_forecasting.py
│   ├── stage3_planning_mpc.py
│   └── stage4_sizing.py
└── tests/                              # Automated pytest suite
```

---

## 🚀 Quickstart

```bash
# From the repository root (or inside module3/)
python3 -m venv .venv
source .venv/bin/activate
pip install -r module3/requirements.txt
pip install --no-deps -e module3

# Run the automated verification suite
pytest module3/tests -v

# Run all 4 reference stages
python module3/solutions/stage1_realtime_control.py
python module3/solutions/stage2_forecasting.py            # synthetic causal PV
python module3/solutions/stage2_forecasting.py --real-data # real PV + irradiance + temp
python module3/solutions/stage3_planning_mpc.py
python module3/solutions/stage4_sizing.py
```

---

## 🎓 Progressive 4-Stage Learning Path

| Stage | Slide Deck | Core Concepts | Simulator Integration | Lab Notebook |
| :--- | :--- | :--- | :--- | :--- |
| **0. Overview** | [`opt_1_intro`](../slides/opt_1_intro/opt_1_intro.pdf) | Copper-plate balance, battery $\eta_c/\eta_d$, time-scale decoupling | `MicrogridConfig`, `Observation` (causal), `Action` | — |
| **1. Real-Time Control** | [`opt_2_RT`](../slides/opt_2_RT/opt_2_RT.pdf) | RBC vs. LP Problem (1) infeasibility vs. Slack LP Problem (2), grid-tied myopic behavior | Implement `BaseController` (`RBC`, `SlackLP`, `GridRT`) & run `MicrogridSimulator` | [`01_realtime_control.ipynb`](labs/01_realtime_control.ipynb) |
| **2. Forecasting** | [`opt_3_forecasting`](../slides/opt_3_forecasting/opt_3_forecasting.pdf) | Naive/Seasonal persistence, Direct & Recursive ARX, MAE/RMSE/Skill, **Pyomo Pinball Loss LP**, daylight coverage | Implement `BaseForecaster` on synthetic & real 15-min PV (`real_pv_15min.csv`) | [`02_forecasting.ipynb`](labs/02_forecasting.ipynb) |
| **3. Planning & MPC** | [`opt_4_planning`](../slides/opt_4_planning/opt_4_planning.pdf) | Day-ahead LP (TOU arbitrage, peak shaving, shiftable load, EV & 1R1C Heat Pump), Open-Loop vs. **Closed-Loop MPC** | Plug Stage 2 `Forecaster` + Stage 3 `MPCController` into `MicrogridSimulator` | [`03_planning_and_mpc.ipynb`](labs/03_planning_and_mpc.ipynb) |
| **4. Optimal Sizing** | [`opt_5_sizing`](../slides/opt_5_sizing/opt_5_sizing.pdf) | 20-year NPV LP, weighted representative days, cyclical SoC, tariff/discount/fuel sensitivities | Implement `BaseSizer` & validate the sized `MicrogridConfig` out-of-sample in `MicrogridSimulator` | [`04_optimal_sizing.ipynb`](labs/04_optimal_sizing.ipynb) |
