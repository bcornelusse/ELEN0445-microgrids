# ELEN0445 — Simulation Examples Index

Code examples in this course are organized by module:

1. **Module 1 & Module 2 — Power Electronics Waveforms & DER Physics ([`01_power_electronics_waveforms.ipynb`](../notebooks/01_power_electronics_waveforms.ipynb))**
   - Maps to [`slides/5_dcdc_rectifiers_and_chargers`](../slides/5_dcdc_rectifiers_and_chargers/5_dcdc_rectifiers_and_chargers.pdf), [`slides/6_inverters_and_gfl_control`](../slides/6_inverters_and_gfl_control/6_inverters_and_gfl_control.pdf), and [`slides/3_power_sources`](../slides/3_power_sources/3_power_sources.pdf).
   - Simulates rectifiers, Buck/Boost DC–DC converters, single- & three-phase inverter waveforms (square, quasi-square, bipolar/unipolar SPWM, 6-step, SVPWM) with FFT spectra, THD-F, $LC$ filtering, and interactive PV/Wind curves.

2. **Module 2 — Power Electronics Control & Microgrid Coordination Demos**
   - **[`mod2_dcdc_and_droop_demo.py`](mod2_dcdc_and_droop_demo.py)** (Maps to [`5_dcdc_rectifiers_and_chargers`](../slides/5_dcdc_rectifiers_and_chargers/5_dcdc_rectifiers_and_chargers.pdf) & [`7_gfm_coordination_and_transitions`](../slides/7_gfm_coordination_and_transitions/7_gfm_coordination_and_transitions.pdf)): Closed-loop bidirectional battery DC–DC charger (CC $\to$ CV $\to$ discharge load step) + two parallel GFM inverters sharing a $6\to 15\text{ kW}$ load step via $P\text{--}f$ droop ($P_1=10\text{ kW}, P_2=5\text{ kW}, f_{\mathrm{sys}}=49.75\text{ Hz}$).
   - **[`mod2_inverter_control_demo.py`](mod2_inverter_control_demo.py)** (Maps to [`6_inverters_and_gfl_control`](../slides/6_inverters_and_gfl_control/6_inverters_and_gfl_control.pdf) & [`7_gfm_coordination_and_transitions`](../slides/7_gfm_coordination_and_transitions/7_gfm_coordination_and_transitions.pdf)): SRF-PLL frequency step tracking, GFL decoupled $dq$ PI current control, islanded GFM frequency-shifting $P/f$ curtailment ($50.2 \to 52.7\text{ Hz}$), and 4-state Synchrocheck active phase alignment.
   - Run from repository root:
     ```bash
     python examples/mod2_dcdc_and_droop_demo.py
     python examples/mod2_inverter_control_demo.py
     ```

3. **Module 3 — Self-Standing Microgrid Simulator & Progressive Labs ([`module3/`](../module3/README.md))**
   - All optimization, forecasting, operational planning/MPC, and sizing implementations now live in the self-standing [`module3/`](../module3/README.md) package (`microgrid_sim`, YAML configs, real & synthetic CSV data, progressive student notebooks/skeletons in `module3/labs/`, and Pyomo + HiGHS reference solutions in `module3/solutions/`).
   - Run all 4 stages via `make sim` or individually:
     ```bash
     python module3/solutions/stage1_realtime_control.py
     python module3/solutions/stage2_forecasting.py
     python module3/solutions/stage3_planning_mpc.py
     python module3/solutions/stage4_sizing.py
     ```
