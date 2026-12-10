# ELEN0445 Microgrids

This microgrids course is given at the Master's level at the Université de Liège (ULiège).
The goal of this course is to be applied and practical, combining physical component modeling, hardware-in-the-loop inverter control, and mathematical optimization & forecasting.
For full details on the course structure, learning outcomes, assessment criteria, and schedule, see the [Teaching Agreement / Engagement Pédagogique (2025–2026)](teaching_agreement_2026.md).

### Prerequisites:
- Notions of electrical circuits analysis ([Livre Circuits Électriques ELEC0053](https://github.com/bcornelusse/livre_circuits_electriques_ELEC0053/))
- Introductory power electronics (e.g., `ELEC0055`, having studied basics and built a Buck DC–DC converter)
- Notions of optimization / mathematical programming
- Notions of scientific computing (we use Python, Pyomo, and the open-source HiGHS solver)

**Instructor:** Bertrand Cornélusse  
**Teaching assistants:** Thomas Stegen, Clément Moureau

---

# Course Schedule (2025–2026)

| Date | Week | Topic | Materials & Code |
| :--- | :---: | :--- | :--- |
| | | **Module 1: Microgrid Foundations & Components** | |
| February 5 | 1 | Introduction (grid context, markets, control hierarchy pointers) | [Slides](slides/1_intro_and_organization/1_intro_and_organization.pdf) |
| | | Microgrid architectures, high-level PE interfaces & connection rules | [Slides](slides/2_architectures/2_architectures.pdf) |
| | | Distributed power generation sources (Wind, PV, Fuel Cells, Microturbines, ICE) | [Slides](slides/3_power_sources/3_power_sources.pdf) |
| | | Energy storage systems | [Slides](slides/4_storage/4_storage.pdf) |
| February 12 | 2 | **Assignment 1 (20%)**: Lab microgrid visit & architecture report | Submit on eCampus |
| | | Hands-on session: PV + storage system discovery & design | SMA Sunny Design Web |
| February 19 | 3 | Industrial site visit (AIM PV + storage infrastructure) | Field visit |
| February 27–Mar 5 | 4–5 | Industrial site design review & feedback with engineers | Discussion session |
| | | **Module 2: Power Electronics Interfaces & Real-Time Microgrid Control** | |
| March 12 | 6 | DC–DC converters, chargers (MPPT, CC–CV, EV) & rectifiers (PFC, AFE) | [Slides](slides/5_dcdc_rectifiers_and_chargers/5_dcdc_rectifiers_and_chargers.pdf) · [Waveforms Notebook](notebooks/01_power_electronics_waveforms.ipynb) |
| | | Inverters (VSC), PWM spectra, L/LC/LCL filters, $dq0$, PLL & GFL control | [Slides](slides/6_inverters_and_gfl_control/6_inverters_and_gfl_control.pdf) · [CC-CV & Droop Demo](examples/mod2_dcdc_and_droop_demo.py) |
| March 19 | 7 | Grid-Forming (GFM), AC/DC droop, $P/f$ shift, VSM, islanding & Synchrocheck | [Slides](slides/7_gfm_coordination_and_transitions/7_gfm_coordination_and_transitions.pdf) · [Control Demo](examples/mod2_inverter_control_demo.py) |
| | | **Assignment 2 (40%)**: Real-time control of the lab microgrid (Typhoon-HIL) | [Statement](projects/ELEN0445_microgrids_lab_in_Typhoon_Hil-v2.pdf) · [Starter Files](projects/ELEN0445_assignment3_THiL_filesv3.zip) |
| April 2 | 9 | Mentored work session on Assignment 2 (Typhoon-HIL) | |
| | | **Module 3: Microgrid Optimization, Forecasting & Sizing (Self-Standing)** | |
| March 26 | 8 | Introduction to optimization, physics primer & real-time LP dispatch | [Intro Slides](slides/opt_1_intro/opt_1_intro.pdf) · [RT Slides](slides/opt_2_RT/opt_2_RT.pdf) · [Stage 1 Lab](module3/labs/01_realtime_control.ipynb) |
| | | Linear programming warm-up notebooks (Pyomo + HiGHS) | [Notebook 1](notebooks/LP%20example%201.ipynb) · [Notebook 2](notebooks/LP%20example%202.ipynb) · [Module 3 Guide](module3/README.md) |
| April 9 | 10 | Microgrid forecasting (persistence, ARX, quantile pinball LP) | [Slides](slides/opt_3_forecasting/opt_3_forecasting.pdf) · [Stage 2 Lab](module3/labs/02_forecasting.ipynb) |
| April 16 | 11 | Operational planning & MPC; optimal sizing considerations | [Planning Slides](slides/opt_4_planning/opt_4_planning.pdf) · [Sizing Slides](slides/opt_5_sizing/opt_5_sizing.pdf) · [Stage 3](module3/labs/03_planning_and_mpc.ipynb) · [Stage 4](module3/labs/04_optimal_sizing.ipynb) |
| | | **Assignment 3 (40%)**: Forecasting, operational planning & sizing | [Description](Homeworks/OPSizing/%C2%B5G_Pres_HW4_1.pdf) · [Files](Homeworks/OPSizing/HW4_1.zip) |
| May 7 | 12 | Presentation of Assignment 2 & Q&A session on Assignment 3 | |

---

## 💻 Self-Standing Module 3 Simulator & Python Labs

Module 3 is packaged as a **self-contained, standalone course unit** in [`module3/`](module3/README.md) so it can also be taught independently to other student cohorts. It provides a causal **`MicrogridSimulator`** driven by YAML system configs (`module3/configs/`) and CSV datasets (`module3/data/`), using **Pyomo** and the open-source **HiGHS** solver (`appsi_highs` via `highspy`, zero commercial solver license required):

1. **Stage 1 — Real-Time Control** ([`opt_2_RT.pdf`](slides/opt_2_RT/opt_2_RT.pdf), pp. 16–30 · [`01_realtime_control.ipynb`](module3/labs/01_realtime_control.ipynb)):
   - Rule-Based Control (RBC) vs. LP Problem (1) infeasibility vs. Slack-penalized LP Problem (2) ($p^+, p^- \ge 0$) and grid-tied myopic RT dispatch.
2. **Stage 2 — Forecasting & Evaluation** ([`opt_3_forecasting.pdf`](slides/opt_3_forecasting/opt_3_forecasting.pdf), pp. 24–42 · [`02_forecasting.ipynb`](module3/labs/02_forecasting.ipynb)):
   - Naive & Seasonal Persistence, Direct & Recursive ARX regression (with real irradiance & temperature in `module3/data/real_pv_15min.csv`), multi-step error scores, and **Pyomo Pinball Loss LP** quantile regression ($\tau \in \{0.10, 0.50, 0.90\}$) with daylight-only calibration & sharpness.
3. **Stage 3 — Operational Planning & MPC** ([`opt_4_planning.pdf`](slides/opt_4_planning/opt_4_planning.pdf), pp. 11–40 · [`03_planning_and_mpc.ipynb`](module3/labs/03_planning_and_mpc.ipynb)):
   - Multi-period Pyomo LP for TOU arbitrage, peak shaving, shiftable appliances, EVs, and 1R1C heat pumps; benchmarks Unmanaged vs. Open-Loop vs. **Closed-Loop Receding Horizon MPC** inside `MicrogridSimulator` using Stage 2 forecasts.
4. **Stage 4 — Optimal Sizing & Validation** ([`opt_5_sizing.pdf`](slides/opt_5_sizing/opt_5_sizing.pdf), pp. 21–65 · [`04_optimal_sizing.ipynb`](module3/labs/04_optimal_sizing.ipynb)):
   - 20-year NPV sizing LP over weighted seasonal representative days with techno-economic sensitivities and out-of-sample validation in `MicrogridSimulator`.

Module 2 also includes standalone dynamic control simulations: [`examples/mod2_dcdc_and_droop_demo.py`](examples/mod2_dcdc_and_droop_demo.py) (bidirectional DC–DC CC–CV charger & parallel GFM $P\text{--}f$ droop sharing) and [`examples/mod2_inverter_control_demo.py`](examples/mod2_inverter_control_demo.py) (SRF-PLL tracking, GFL $dq$ current loops, islanded $P/f$ curtailment, and 4-state Synchrocheck reconnection).

### Quick Setup & Execution

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r module3/requirements.txt
pip install --no-deps -e module3

# Run automated verification suite & all simulations
make test
make sim
```

For full details on the standalone Module 3 simulator, configs, and progressive lab workflow, see [`module3/README.md`](module3/README.md) and [`examples/README.md`](examples/README.md).
