# ELEN0445 Microgrids

This microgrids course is given at the Master's level at the Université de Liège (ULiège).
The goal of this course is to be applied and practical, combining physical component modeling, hardware-in-the-loop inverter control, and mathematical optimization & forecasting.
For full details on the course structure and learning outcomes, see the [Teaching Agreement / Engagement Pédagogique](teaching_agreement_2026.md).

### Prerequisites:
- Notions of electrical circuits analysis ([Livre Circuits Électriques ELEC0053](https://github.com/bcornelusse/livre_circuits_electriques_ELEC0053/))
- Introductory power electronics (e.g., `ELEC0055`, having studied basics and built a Buck DC–DC converter)
- Notions of optimization / mathematical programming
- Notions of scientific computing (we use Python, Pyomo, and the open-source HiGHS solver)

**Instructor:** Bertrand Cornélusse  
**Teaching assistants:** Thomas Stegen, Clément Moureau

---

# Course Schedule (2026–2027)

The course is organized in **three modules**. Sessions take place on **Thursday mornings** (second quadrimester, February–May 2027). The schedule below is generated from [`schedule.csv`](schedule.csv).

| Date | Week | Topic | Materials & Code |
| :--- | :---: | :--- | :--- |
| | | **Module 1: Microgrid Foundations & Components** | |
| February 4 | 1 | Introduction & course organization | [Slides](slides/1_intro_and_organization/1_intro_and_organization.pdf) |
|  |  | Microgrid Architectures & Interface Overview | [Slides](slides/2_architectures/2_architectures.pdf) |
|  |  | Distributed Power Generation Sources | [Slides](slides/3_power_sources/3_power_sources.pdf) |
| February 11 | 2 | Energy Storage Systems | [Slides](slides/4_storage/4_storage.pdf) |
|  |  | B37 lab microgrid visit & PV + storage discovery |  |
| | | **Module 2: Power Electronics Interfaces & Real-Time Microgrid Control** | |
| February 18 | 3 | DC–DC Converters, Chargers & Rectifiers | [Slides](slides/5_dcdc_rectifiers_and_chargers/5_dcdc_rectifiers_and_chargers.pdf) · [Waveforms Notebook](notebooks/01_power_electronics_waveforms.ipynb) · [CC–CV & Droop Demo](examples/mod2_dcdc_and_droop_demo.py) |
| February 25 | 4 | Inverters (VSC), Synchronization & Grid-Following Control | [Slides](slides/6_inverters_and_gfl_control/6_inverters_and_gfl_control.pdf) |
| March 4 | 5 | *(to be defined)* |  |
| March 11 | 6 | Industrial site visit (to be confirmed) |  |
| March 18 | 7 | Grid-Forming Control, Real-Time Coordination & Transitions | [Slides](slides/7_gfm_coordination_and_transitions/7_gfm_coordination_and_transitions.pdf) · [Inverter Control Demo](examples/mod2_inverter_control_demo.py) |
| | | **Module 3: Microgrid Optimization, Forecasting & Sizing (Self-Standing)** | |
| March 25 | 8 | Optimization and forecasting module overview / Real-time optimization in microgrids | [Intro Slides](slides/opt_1_intro/opt_1_intro.pdf) · [RT Slides](slides/opt_2_RT/opt_2_RT.pdf) · [Stage 1 Lab](module3/labs/01_realtime_control.ipynb) · [LP Notebook 1](notebooks/LP%20example%201.ipynb) · [LP Notebook 2](notebooks/LP%20example%202.ipynb) · [Module 3 Guide](module3/README.md) |
| April 1 | 9 | Forecasting energy time series | [Slides](slides/opt_3_forecasting/opt_3_forecasting.pdf) · [Stage 2 Lab](module3/labs/02_forecasting.ipynb) |
| April 8 | 10 | Operational Planning | [Slides](slides/opt_4_planning/opt_4_planning.pdf) · [Stage 3 Lab](module3/labs/03_planning_and_mpc.ipynb) |
| April 15 | 11 | Optimal Sizing of Microgrids | [Slides](slides/opt_5_sizing/opt_5_sizing.pdf) · [Stage 4 Lab](module3/labs/04_optimal_sizing.ipynb) |
| May 13 | 12 | Industrial site design review & feedback with engineers |  |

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

### Building the slides

Slides are LaTeX Beamer decks in `slides/<deck>/` (`<deck>.tex` + `content.tex`). To compile one or more decks and get a summary of errors and overfull boxes (logs in `slides/_build_logs/`):

```bash
bash compile_slides.sh 5_dcdc_rectifiers_and_chargers 6_inverters_and_gfl_control
```

Without arguments it compiles every deck. `make slides` also compiles all decks; `make all` runs `test`, `sim` and `slides`.

For full details on the standalone Module 3 simulator, configs, and progressive lab workflow, see [`module3/README.md`](module3/README.md) and [`examples/README.md`](examples/README.md).
