# ELEN0445-1 / ELEN0445-A-a: Microgrids
## Teaching Agreement & Course Specification (Engagement Pédagogique) — Academic Year 2025–2026

**Institution:** Université de Liège (ULiège) — Faculty of Applied Sciences  
**Program:** Master of Science in Electrical Engineering / Master of Science in Electromechanical Engineering  
**Official Course Repository:** [GitHub bcornelusse/ELEN0445-microgrids](https://github.com/bcornelusse/ELEN0445-microgrids)  

---

## 📑 Summary Metadata / Métadonnées Générales

| Field / Champ | Detail / Description |
| :--- | :--- |
| **Course Code / Code cours** | **ELEN0445-1** (ELEN0445-A-a) |
| **Course Title / Intitulé** | **Microgrids** (*Microréseaux*) |
| **Credits / Crédits ECTS** | **5 ECTS** |
| **Cycle / Niveau** | Master (Graduate level) |
| **Period / Période** | **Second Quadrimester (Q2)** — February to May |
| **Workload / Volume horaire** | **60 Contact Hours**: 18h Th (Theory), 18h Pr (Practice/Tutorials), 24h Proj (Projects/Assignments), 1J T.t. (Field trip / Lab visits) |
| **Language of Instruction** | **English** (*Langue anglaise*) |
| **Delivery Mode** | **Face-to-face** (*Présentiel*) with computer-aided simulations & laboratory testbenches |
| **Lead Instructor / Titulaire** | **Prof. Bertrand Cornélusse** (`bertrand.cornelusse@uliege.be`) |
| **Teaching Assistants / Collaborateurs** | **Thomas Stegen** (`thomas.stegen@uliege.be`), **Clément Moureau** (`clement.moureau@uliege.be`) |
| **Assessment / Évaluation** | **Continuous assessment** through progressive group assignments (written reports & oral defenses) + September resit session |

---

# PART I: English Version (Course Specification)

## 1. Learning Unit Contents

Microgrids are localized electrical power systems that integrate distributed energy resources (renewable generation, energy storage, and flexible loads) within clearly defined electrical boundaries. They can operate either connected to the main utility grid (*grid-tied mode*) or isolated from it (*islanded mode*). Driven by the rapid cost reduction of solar photovoltaics and battery storage, the electrification of heating and transport, and advances in power electronics and digital control, microgrids play a pivotal role in the energy transition, local energy communities (LECs), and resilient power system architectures.

The course adopts a systems engineering and applied mathematical optimization approach. Unless stated otherwise, internal distribution line impedances are neglected (*copper-plate assumption*) to focus deeply on conversion interfaces, control dynamics, forecasting, operational planning, and economic sizing.

The course is structured into **three comprehensive modules**:

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                                   ELEN0445: MICROGRIDS                                  │
└────────────────────────────────────────────┬────────────────────────────────────────────┘
                                             │
      ┌──────────────────────────────────────┼──────────────────────────────────────┐
      ▼                                      ▼                                      ▼
┌───────────────────────────┐  ┌───────────────────────────┐  ┌───────────────────────────┐
│         MODULE 1          │  │         MODULE 2          │  │         MODULE 3          │
│ Foundations & Components  │  │ Power Electronics &       │  │ Optimization, Forecasting │
│ (System View)             │  │ Real-Time Control         │  │ & Investment Sizing       │
├───────────────────────────┤  ├───────────────────────────┤  ├───────────────────────────┤
│ • Value streams & markets │  │ • Buck -> Boost, DAB, BESS│  │ • Optimization taxonomy   │
│ • Control hierarchy ptrs  │  │ • MPPT & CC-CV chargers   │  │ • Real-time dispatch (LP) │
│ • AC, DC & Hybrid grids   │  │ • Rectifiers, PFC & AFE   │  │ • Slack feasibility       │
│ • 4 PE converter families │  │ • VSC, PWM, filters, dq0  │  │ • Persistence vs ML AR    │
│ • Wind, PV, FC, MT, ICE   │  │ • PLL & GFL current loops │  │ • Quantile pinball loss   │
│ • Batteries & degradation │  │ • GFM, AC/DC droop & VSM  │  │ • Multi-period Day-Ahead  │
│ • Lab B37 discovery (A1)  │  │ • Islanding & Synchrocheck│  │ • MPC & 20-yr sizing (A3) │
└───────────────────────────┘  └───────────────────────────┘  └───────────────────────────┘
```

### Module 1: Microgrid Foundations, Architectures, Power Sources & Storage
- **Introduction, History & Control Roadmap** (`slides/1_intro_and_organization`): Edison DC vs. Westinghouse/Tesla AC paradigm; value creation mechanisms (tariff arbitrage, capacity peak shaving, FCR/aFRR/mFRR ancillary services, resilience); local energy communities (LECs); MeryGrid demonstrator; 4-level hierarchical control roadmap pointing to Module 2 (device & primary stability) and Module 3 (supervisory dispatch, MPC, and planning).
- **Microgrid Architectures & High-Level Interfaces** (`slides/2_architectures`): AC ($1\phi/3\phi$, radial/ring/ladder), DC, and hybrid AC/DC microgrids; PCC switching (ATS vs. STS); high-level black-box overview of the four main power electronics interface families (rectifiers, DC--DC, inverters/VSC, AC--AC) and functional roles (GFL, GFM, grid-supporting); Synergrid C10/11 & EnFluRi scope.
- **Distributed Power Generation Sources** (`slides/3_power_sources`):
  - *Wind Turbines*: Aerodynamics, Betz limit ($C_{p,\max} = 16/27 \approx 59.3\%$), variable-speed concepts (DFIG, PMSG Types 1/3/4), 4-region power curves.
  - *Solar Photovoltaics (PV)*: Semiconductor physics, 5-parameter single-diode circuit, irradiance/temperature sensitivity, partial shading bypass diodes, array architectures, and conceptual MPPT overview (pointing to Module 2 for converter control).
  - *Dispatchable DERs*: Fuel cells (PEMFC/SOFC polarization curves), recuperated CHP microturbines, and ICE gensets (Otto/Diesel cycles, inertia, Willans affine fuel curve bridge to Module 3).
- **Energy Storage Systems (ESS)** (`slides/4_storage`):
  - *Electrochemical & Alternative Storage*: Lithium-ion (LFP, NMC), lead-acid, redox flow batteries, supercapacitors, flywheels, hydrogen, PHS, and thermal storage.
  - *Parameters, Models & Aging*: SoC, DoD, SoH, C-rate, $\eta_{\mathrm{ch}}/\eta_{\mathrm{dis}}$, cycle & calendar aging, equivalent circuit vs. linearized energy-tank models, and CC--CV charging principles.

### Module 2: Power Electronics Interfaces & Real-Time Microgrid Control
Building directly on students' introductory power electronics prerequisite (having studied converter basics and built a Buck DC--DC converter):
- **DC--DC Converters, Chargers & Rectifiers** (`slides/5_dcdc_rectifiers_and_chargers`):
  - Switching-leg PWM & dead-time, switch losses, Si MOSFET / IGBT / SiC--GaN map, ripple / THD-F / true PF metrics.
  - Non-isolated DC--DC (Buck, Boost, Buck-Boost, bidirectional battery leg) and isolated HF stages (Push-Pull / DAB); averaged dynamics and cascaded inner-current / outer-voltage PI loops.
  - Individual device controllers: PV MPPT (impedance matching, P&O, Incremental Conductance, off-MPP curtailment), bidirectional CC--CV battery charger control, EV AC/DC/V2G chargers, and low-ripple fuel-cell boost stages.
  - Rectifiers & Active Front-Ends: $1\phi$/$3\phi$ diode bridges vs. $1\phi$ Boost PFC and $3\phi$ bidirectional PWM Active Front-End (AFE).
- **Inverters (VSC), Synchronization & Grid-Following Control** (`slides/6_inverters_and_gfl_control`):
  - Single-phase H-bridge & three-phase 6-switch VSC waveforms and FFT harmonic spectra (square, quasi-square, bipolar/unipolar SPWM, 6-step, SVPWM); DC-link bound ($V_{\mathrm{dc}} \ge \hat{V}_{\text{ac}}$) and L/LC/LCL output filter design.
  - Clarke ($abc \to \alpha\beta0$) and Park ($dq0$) transforms; instantaneous $P, Q$; $3\phi$ SRF-PLL and $1\phi$ SOGI-PLL.
  - Individual GFL cascaded control: decoupled $dq$ inner current PI loops with cross-coupling feedforward and outer $PQ$, $V_{\mathrm{dc}}$-link, and battery CC--CV loops.
- **Grid-Forming Control, Real-Time Coordination & Transitions** (`slides/7_gfm_coordination_and_transitions`):
  - *Grid-Forming (GFM)*: Weak grids (SCR & inertia), cascaded voltage/current loops with current limiting and virtual impedance ($Z_v = R_v + sL_v$).
  - *Real-Time Multi-Device Coordination*: Primary AC $P\text{--}f$ and $Q\text{--}V$ droop, DC-bus voltage droop ($P\text{--}V_{\text{dc}}$) for DC & Hybrid microgrids, communication-free $P/f$ PV curtailment ($50.2\text{--}52.7\text{ Hz}$), Synergrid C10/11 Annex D $Q(V)$ support, and Virtual Synchronous Machine (VSM) inertia emulation.
  - *Protection, Islanding & Active Reconnection*: Inrush softstart/pre-charge, C10/11 Annex C separation settings, anti-islanding detection & low-fault-current inverter protection ($1.2\text{--}1.5\,I_{\mathrm{nom}}$), UPS load shedding, and 4-state Synchrocheck reconnection ($\Delta V < 5\%, \Delta\theta < 5^\circ, 0.5\text{ s}$).
  - *Experimental / HIL Integration*: Hardware-in-the-loop simulation & B37 Room 0/64 lab validation (`examples/mod2_dcdc_and_droop_demo.py`, `examples/mod2_inverter_control_demo.py`).

### Module 3: Microgrid Optimization, Forecasting, Planning & Investment Sizing
- **Mathematical Programming Foundations**:
  - Optimization problem taxonomy: Linear Programs (LP), Quadratic Programs (QP), Mixed-Integer Linear Programs (MILP). Duality, shadow prices, and economic interpretation.
- **Real-Time Optimization (Secondary Control Layer)**:
  - Formulation of real-time power dispatch: Rule-Based Control (RBC) merit-order heuristics vs. Linear Programming dispatch.
  - Overload handling and infeasibility: Transition from standard dispatch (Problem 1) to slack-penalized formulation (Problem 2) enabling graceful generation curtailment/spill ($p^+$) and load shedding ($p^-$).
  - Asymmetrical battery dynamics: Linearized charge/discharge efficiencies ($\eta_{ch}, \eta_{dis}$) and SoC bounds.
  - Grid-tied power dispatch under time-varying import and feed-in export tariffs.
- **Microgrid Forecasting**:
  - Taxonomy: Deterministic point forecasts vs. probabilistic forecasts (quantiles, predictive intervals, densities); lead times ($k \in [1, 24]$h) and forecasting horizons ($T$).
  - Baseline models: Naive persistence, seasonal persistence (24-hour diurnal patterns).
  - Machine learning regression: Autoregressive (AR/ARX) models and linear/penalized regression for renewable generation and electrical load.
  - Performance metrics: Bias, Mean Absolute Error (MAE), Root Mean Square Error (RMSE), Normalized MAE/RMSE (NMAE, NRMSE), skill score against persistence across multi-step lead times.
  - Probabilistic forecasting: Quantile regression via Pinball Loss optimization formulated as an LP ($\tau \in \{0.10, 0.50, 0.90\}$); evaluation of calibration (empirical coverage) and sharpness (interval width).
- **Operational Planning & Receding Horizon MPC (Tertiary Control Layer)**:
  - Day-ahead multi-period scheduling (24h/48h) formulated as an LP/MILP.
  - Time-of-Use (TOU) tariff arbitrage and self-consumption maximization.
  - Peak shaving: Contracted capacity limits, maximum power constraints, and demand charge penalties.
  - Demand-Side Management (DSM): Modeling shiftable and interruptible appliances, electric vehicle (EV) charging constraints (arrival/departure times, target SoC), and thermal comfort loads (heat pump coupled to building thermal capacity).
  - Receding Horizon Model Predictive Control (MPC): Open-loop schedule vs. closed-loop rolling horizon re-optimization to mitigate real-time forecast errors.
- **Long-Term Asset Sizing & Investment Planning**:
  - Joint multi-year (20-year) Net Present Value (NPV) maximization (equivalent to discounted CAPEX + OPEX minimization) with discount rate $d$.
  - Decision variables: PV peak capacity ($W^{PV}$), battery storage capacity and power rating ($W^{bat}, P^{bat}$), backup genset ($P^{gen}$), and contracted grid connection ($P^{grid}$).
  - Representative days clustering: Selection of typical seasonal days with annual weights ($\sum w_d = 365$) and cyclical storage boundary constraints ($s_{d, N} = s_{d, 0}$).
  - Techno-economic sensitivity analysis: Feed-in tariff policy, discount rate variations, fuel price inflation, and reliability criteria.

---

## 2. Learning Outcomes (Acquis d'Apprentissage)

This course contributes to learning outcomes **I.1, I.2, III.1–4, IV.1, IV.3, IV.6, VI.1, VI.2** of the MSc in Electrical Engineering. By the end of the course, students will be able to:
- **Model** DERs (PV with MPPT, wind, gensets, battery degradation) and network topologies (AC, DC, hybrid).
- **Design & test** inverter control (GFL/GFM, $dq0$ current loops, PLL, droop) in real time on Typhoon-HIL.
- **Develop & evaluate** solar and load forecasting models (persistence, AR ML, pinball loss quantile regression).
- **Formulate & solve** real-time dispatch (slacks), day-ahead planning (DSM, EV, MPC), and 20-year sizing LP models.
- **Execute** engineering designs (SMA Sunny Design Web, audits), author concise reports (max 9 pp.), and defend choices orally.

---

## 3. Prerequisite Knowledge and Skills

To derive maximum benefit from this course, students are expected to possess:
- **Circuit Theory & Electrical Systems**: Thorough understanding of AC/DC circuit analysis, three-phase systems, phasors, and active/reactive power (prerequisite: `ELEC0053` *Circuits Électriques* or equivalent).
- **Power Systems & Power Electronics Notions**: Familiarity with basic electrical machines, grid operation, and power converters (e.g., `ELEC0055` *Elements of Power Electronics*, `ELEC0447` / `ELEC0448` *Power Systems*).
- **Mathematical Programming & Statistics**: Elementary notions of linear algebra, continuous optimization (objective function, constraints, LP standard form), and basic probability/statistics.
- **Scientific Computing in Python**: Proficiency in writing clean, structured Python code using `NumPy`, `SciPy`, `Pandas`, and `Matplotlib`.

---

## 4. Planned Learning Activities & Teaching Methods

The course adopts a blended, highly applied pedagogy combining theoretical grounding, interactive computing, laboratory experimentation, and an industrial field visit:

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                              WEEKLY TEACHING DISTRIBUTION                               │
├───────────────────────┬───────────────────────┬─────────────────┬───────────────────────┤
│    18h Theory (Th)    │   18h Practice (Pr)   │ 24h Project (Proj)│    1 Day Field (Tt)   │
│  Interactive lectures │  Hands-on computing & │ 4 group project  │  B37 microgrid lab &  │
│  on physics, control  │  simulation tutorials │ assignments with │  AIM industrial site  │
│    & optimization     │ (Python, Colab, SMA)  │ active mentoring │  visit & audit        │
└───────────────────────┴───────────────────────┴─────────────────┴───────────────────────┘
```

### Detailed Schedule & Activities

| Week / Date | Module | Type | Topic / Activity | Associated Deliverable / Tool |
| :---: | :---: | :---: | :--- | :--- |
| **W1** (Feb 5) | Mod 1 | 4h Th | **Foundations, Architectures, Sources & Storage**: Value streams, control roadmap, AC/DC/Hybrid, 4 PE families, DERs, and ESS. | Slide decks 1, 2, 3, 4 |
| **W2** (Feb 12) | Mod 1 | 2h Pr + 2h Tt | **Laboratory Visit & PV+Storage Discovery**: On-site visit of Room 0/64 (Building B37) and hands-on discovery with SMA Sunny Design Web. | **Assignment 1 (20%)** statement (on eCampus) |
| **W3–W5** | Mod 1 | 1J Tt + 3h Pr | **Industrial Field Visit & Feedback**: On-site visit of AIM facilities and engineering review discussion. | Field visit & feedback session |
| **W6** (Mar 12) | Mod 2 | 4h Th | **DC--DC, Chargers, Rectifiers, VSC & GFL**: Buck $\to$ Boost/DAB, MPPT, CC--CV, PFC/AFE, PWM spectra, L/LC/LCL, $dq0$, PLL, GFL loops. | Slide decks 5 & 6; `01_power_electronics_waveforms.ipynb`; `mod2_dcdc_and_droop_demo.py` |
| **W7** (Mar 19) | Mod 2 | 2h Th + 2h Pr | **GFM Control, Coordination & Transitions**: Virtual impedance, AC/DC droop, $P/f$ & $Q(V)$, VSM, C10/11 islanding & Synchrocheck. | Slide deck 7; `mod2_inverter_control_demo.py`; **Assignment 2 (40%)** statement |
| **W8** (Mar 26) | Mod 3 | 4h Th + Pr | **Optimization Foundations & Real-Time Dispatch**: LP formulation, duality, shadow prices, RBC vs. LP dispatch, slack feasibility. | Slide decks `opt_1`, `opt_2`; `module3/` Stage 1 |
| **W9** (Apr 2) | Mod 2 | 4h Pr/Proj | **Mentored Work Session**: Supervised laboratory work on Assignment 2 real-time control. | In-lab testing and tuning |
| **W10** (Apr 9) | Mod 3 | 4h Th + Pr | **Microgrid Forecasting**: Time series, naive/seasonal persistence, ML AR/ARX, multi-step errors, and quantile pinball loss LP. | Slide deck `opt_3`; `module3/` Stage 2 |
| **W11** (Apr 16) | Mod 3 | 4h Th + Pr | **Operational Planning, MPC & Sizing Capstone**: Day-ahead LP, TOU, peak shaving, DSM (EV, heat pump), MPC, and 20-year NPV sizing. | Slide decks `opt_4`, `opt_5`; `module3/` Stages 3 & 4; **Assignment 3 (40%)** statement |
| **W12** (May 7) | Mod 3 | 4h Pr/Proj | **Assignment 2 Presentations & Assignment 3 Q&A**: Oral defense of Assignment 2 and support on the optimization & sizing project. | Presentation of Assignment 2 |
| **Exam Period** | Mod 3 | — | **Final Defense**: Oral defense of Assignment 3 and project interview. | Assignment 3 report (max 9 pp.) |

---

## 5. Assessment Methods and Criteria

Assessment is conducted through **continuous evaluation** of **3 progressive group assignments** (1 per module) during the quadrimester, complemented by oral defenses. There is no traditional written closed-book exam in the first session.

### First Session (June) Grade Breakdown

```
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                    CONTINUOUS EVALUATION (3 Assignments — 1 per Module)                 │
├───────────────────────────┬─────────────────────────────┬───────────────────────────────┤
│    Assignment 1 (20%)     │     Assignment 2 (40%)      │     Assignment 3 (40%)        │
│   Module 1 — B37 Lab      │  Module 2 — PE & RT Control │  Module 3 — Opt. & Sizing     │
│  Single-Wire Architecture │  Control Design & Demo      │  Report (25%) + Oral (15%)    │
└───────────────────────────┴─────────────────────────────┴───────────────────────────────┘
```

1. **Assignment 1 (20% — Module 1)**: Laboratory Microgrid Discovery & Architecture Report (individual or pairs). Assessment based on clarity of single-wire diagrams, identification of protection/switching/interface devices, and understanding of lab electrical boundaries.
2. **Assignment 2 (40% — Module 2)**: Power Electronics & Real-Time Microgrid Control Project (groups of 2–3). Assessment based on individual converter control loops, real-time coordination (GFM/GFL, droop, $P/f$, transitions), and experimental/HIL demonstration.
3. **Assignment 3 (40% — Module 3)**: Comprehensive Forecasting, Operational Planning & Sizing (groups of 2–3):
   - **Written Engineering Report (25%)**: Strictly limited to **9 pages** (excluding appendices). Must focus on modeling formulation, optimization results, and sensitivity analysis rather than repeating the assignment text. Evaluated on mathematical rigor (LP/MILP slacks, bounds, objective), visualization clarity, critical techno-economic analysis, and clean reproducible Pyomo + HiGHS code.
   - **Oral Defense & Theoretical Q&A (15%)**: 20-minute group presentation followed by individual questioning covering the project decisions and core course concepts.

### Evaluation Rubric & Criteria
- **Technical Rigor & Mathematical Accuracy**: Exactness of energy balance, physical limits, and optimization constraints.
- **Critical Thinking & Engineering Judgment**: Ability to explain non-intuitive solver solutions, trade-offs between CAPEX and OPEX, and economic implications.
- **Code Quality & Reproducibility**: Clean Python scripts executing without error using open-source solvers (HiGHS).
- **Communication & Professionalism**: High quality of report formatting, compliance with page limits, concise technical writing, and active participation in oral discussions.

### Second Session (August / September)
Students who fail the first session or cannot attend must submit:
- A thoroughly revised and updated version of the failed project assignment(s).
- An individual comprehensive oral examination covering both theoretical lecture concepts and project modeling defense (100% of the second session grade, or weighted in combination with retained passing coursework).

---

## 6. Course Materials and References

### Primary Course Resources
- **GitHub Repository**: [https://github.com/bcornelusse/ELEN0445-microgrids](https://github.com/bcornelusse/ELEN0445-microgrids) (contains all LaTeX Beamer slide decks in PDF, the self-standing `module3/` simulator & progressive labs, Assignment 3 & 4 statements, and guidelines).
- **eCampus Platform**: Course announcements, Assignments 1 & 2 statements, submission portals, grading rubrics, and supplementary datasets.
- **Self-Standing Module 3 Suite (`module3/`)**: Causal `MicrogridSimulator`, YAML configs, real/synthetic CSV data, 4 progressive lab notebooks & solutions using **Pyomo** and the open-source **HiGHS** solver (`appsi_highs`).

### Recommended Reference Literature
- **Primary Reference Textbook**:
  - A. Kwasinski, W. Weaver, and R. Balog, *Microgrids and other local area power and energy networks*, Cambridge University Press, 2016. (ISBN: 978-1107120198).
- **Power Electronics & Inverter Control References**:
  - A. Yazdani and R. Iravani, *Voltage-Sourced Converters in Power Systems: Modeling, Control, and Applications*, IEEE Press / John Wiley & Sons, 2010.
  - N. Mohan, T. M. Undeland, and W. P. Robbins, *Power Electronics: Converters, Applications, and Design*, 3rd Edition, Wiley, 2002.
- **Optimization & Microgrid Management Papers**:
  - B. Cornélusse, D. Ernst, L. Warichet, and W. Legros, *"Efficient management of a connected microgrid in Belgium"*, Proceedings of the 24th International Conference on Electricity Distribution (CIRED), Glasgow, June 2017. ([ORBi Link](https://orbi.uliege.be/handle/2268/211726)).

---

<br/>

---

# PART II: Version Française (Engagement Pédagogique Officiel)

## 1. Contenus de l'Unité d'Enseignement

Les microréseaux (*microgrids*) sont des réseaux électriques localisés intégrant des sources de production décentralisée (photovoltaïque, éolien, groupes électrogènes), du stockage d'énergie et des charges flexibles, fonctionnant soit en parallèle avec le réseau public de distribution (*grid-tied*), soit de manière autonome (*îloté*). La forte baisse des coûts du solaire et des batteries, l'électrification de la mobilité et du chauffage, ainsi que l'avènement d'une électronique de puissance intelligente placent les microréseaux au cœur de la transition énergétique et des communautés d'énergie locale.

Le cours aborde ces systèmes avec une vision intégrée d'ingénierie et d'optimisation mathématique. L'hypothèse de la plaque de cuivre (*copper plate*) est généralement adoptée pour concentrer l'effort sur le contrôle des convertisseurs, la prévision, la planification opérationnelle et le dimensionnement optimal.

Le programme se décline en **trois modules thématiques** :

1. **Module 1 : Fondations, Architectures, Sources de Production et Stockage**
   - Introduction (historique Edison/Tesla, mécanismes de création de valeur, marchés et services auxiliaires, communautés d'énergie - projet MeryGrid) et vue hiérarchique des niveaux de commande pointant vers les Modules 2 et 3.
   - Architectures de microréseaux (`2_architectures`) : bus AC, DC et hybride AC/DC, commutateurs ATS/STS, introduction haut niveau aux 4 grandes familles d'interfaces d'électronique de puissance (redresseurs, DC--DC, onduleurs, AC--AC) et rôles GFL/GFM, principes Synergrid C10/11 et capteur EnFluRi.
   - Sources de production (`3_power_sources`) : éolien (limite de Betz, $C_p(\lambda,\beta)$, génératrices DFIG/PMSG), photovoltaïque (modèle 5 paramètres à une diode, ombrage partiel, aperçu MPPT vers Module 2), piles à combustible (PEMFC/SOFC), microturbines CHP et groupes électrogènes (courbes de Willans vers Module 3).
   - Stockage d'énergie (`4_storage`) : batteries Li-ion (LFP, NMC), plomb, flux redox, supercondensateurs, hydrogène, pompage-turbinage et thermique ; SoC, DoD, SoH, rendements asymétriques ($\eta_{ch}, \eta_{dis}$), vieillissement cyclique/calendaire et principe CC--CV.
2. **Module 2 : Interfaces d'Électronique de Puissance et Commande Temps Réel**
   - En s'appuyant sur un cours introductif d'électronique de puissance (hacheur Buck) :
   - Convertisseurs DC--DC, chargeurs et redresseurs (`5_dcdc_rectifiers_and_chargers`) : Boost, Buck-Boost, bras bidirectionnel et étages isolés (DAB) ; boucles PI en cascade ; commande MPPT (P&O, conductance incrémentale), chargeurs batterie CC--CV, bornes VE (OBC, DC rapide, V2G), étage pile à combustible ; redresseurs à diodes vs Boost PFC et AFE triphasé bidirectionnel.
   - Onduleurs (VSC), synchronisation et commande *Grid-Following* (`6_inverters_and_gfl_control`) : topologies mono/triphasées, spectres PWM (unipolaire, SVPWM), filtres L/LC/LCL, transformations de Clarke/Park ($dq0$), PLL (SRF-PLL / SOGI-PLL), boucles internes de courant découplées et boucles externes $PQ$ / $V_{\mathrm{dc}}$ / CC--CV.
   - Commande *Grid-Forming* et coordination temps réel (`7_gfm_coordination_and_transitions`) : impédance virtuelle, statismes AC ($P\text{--}f$, $Q\text{--}V$) et DC ($P\text{--}V_{\mathrm{dc}}$), écrêtement $P(f)$ ($50.2\text{--}52.7\text{ Hz}$), support $Q(V)$ (C10/11 Annexe D), machine synchrone virtuelle (VSM), pré-charge / *softstart*, détection d'îlotage et protections C10/11 Annexe C, et reconnexion active par Synchrocheck.
3. **Module 3 : Optimisation, Prévision, Planification et Dimensionnement d'Investissement**
   - Programmation mathématique : programmation linéaire (LP), quadratique (QP), et mixte en nombres entiers (MILP), dualité et prix marginaux.
   - Optimisation temps réel : comparaison entre heuristique de contrôle basée sur des règles (RBC) et répartition optimale par LP ; gestion des infaisabilités de surcharge via variables d'écart (*slacks*) avec pénalités de délestage et d'écrêtement ; suivi dynamique du SoC.
   - Prévision pour microréseaux : prévisions ponctuelles et probabilistes de la production solaire et de la consommation ; modèles de référence (persistance naïve, saisonnière) et modèles d'apprentissage automatique (autorégressifs AR/ARX) ; métriques d'erreur multi-horizons (Biais, MAE, RMSE, NMAE, NRMSE) ; régression quantile par minimisation de la perte Pinball en LP (couverture empirique et acuité).
   - Planification opérationnelle et commande prédictive (MPC) : ordonnancement journalier (*day-ahead*) multi-période ; arbitrage tarifaire (TOU) ; écrêtement des pointes de puissance (*peak shaving*) ; gestion de la demande (DSM) avec charges déplaçables, recharge intelligente de véhicules électriques et confort thermique (pompe à chaleur et inertie du bâtiment) ; commande prédictive à horizon fuyant (MPC) pour compenser les erreurs de prévision en boucle fermée.
   - Dimensionnement optimal des actifs : minimisation de la Valeur Actuelle Nette (VAN / NPV) sur 20 ans combinant CAPEX initial et OPEX actualisé (taux d'actualisation $d$) ; méthode des journées représentatives avec contraintes cycliques de stockage ; études de sensibilité technico-économiques (tarifs d'injection, prix des carburants, coût du capital).

---

## 2. Acquis d'Apprentissage (Objectifs Pédagogiques)

Ce cours contribue aux acquis d'apprentissage **I.1, I.2, III.1–4, IV.1, IV.3, IV.6, VI.1, VI.2** du programme d'ingénieur civil électricien. Au terme du cours, l'étudiant sera capable de :
- **Modéliser** les sources renouvelables (PV/MPPT, éolien, diesel, batteries/dégradation) et les topologies (AC, DC, hybride).
- **Concevoir et tester** la commande d'onduleurs (GFL/GFM, boucles $dq$, PLL, statismes) en temps réel sur banc Typhoon-HIL.
- **Formuler et résoudre** des problèmes de dispatch temps réel (slacks), planification (DSM, VE, MPC) et dimensionnement LP sur 20 ans.
- **Développer et évaluer** des modèles de prévision de production/consommation (persistance, régression ML, quantiles).
- **Dimensionner** des installations réelles (outils SMA Sunny Design Web, audit), rédiger un rapport synthétique (max 9 p.) et défendre oralement ses choix.

---

## 3. Prérequis et Connaissances Préalables

- **Théorie des circuits et systèmes électriques** : Analyse des circuits AC/DC, régimes triphasés, puissances active et réactive (cours `ELEC0053` *Circuits Électriques* ou équivalent).
- **Électronique de puissance et réseaux électriques** : Notions de hacheurs, onduleurs, transformateurs et stabilité élémentaire (`ELEC0055`, `ELEC0447`).
- **Programmation mathématique et calcul scientifique** : Bases d'algèbre linéaire, formulation de problèmes d'optimisation (fonction objectif, contraintes) et programmation en **Python** (`NumPy`, `SciPy`, `Pandas`, `Matplotlib`).

---

## 4. Méthodes d'Enseignement et Activités d'Apprentissage

Enseignement dispensé **exclusivement en présentiel**, favorisant l'apprentissage actif par projet :
- **18h de cours théoriques magistraux interactifs** : exposés des concepts physiques, théories de commande et formalismes d'optimisation.
- **18h de travaux pratiques et séances informatiques** : prise en main d'outils professionnels (SMA Sunny Design Web) et modélisation en Python (Pyomo + solveur open-source HiGHS).
- **24h de projets encadrés en équipe (3 devoirs — 1 par module)** :
  - *Devoir 1 (Module 1 — 20%)* : Découverte et modélisation unifilaire du microréseau du laboratoire B37.
  - *Devoir 2 (Module 2 — 40%)* : Électronique de puissance et commande temps réel d'un microréseau.
  - *Devoir 3 (Module 3 — 40%)* : Prévision, planification opérationnelle (MPC) et dimensionnement sur 20 ans d'un microréseau résidentiel complet.
- **1 Journée de travaux de terrain et visites (1J T.t.)** : Visite technique du site industriel d'AIM et manipulations dans le laboratoire didactique B37.

---

## 5. Modalités d'Évaluation et Critères

L'évaluation repose sur le **contrôle continu** tout au long du deuxième quadrimestre :

- **Première session (Juin)** :
  - **Devoir 1 (20% — Module 1)** : Rapport d'analyse de l'architecture du microréseau de laboratoire B37.
  - **Devoir 2 (40% — Module 2)** : Implémentation et démonstration de la commande des convertisseurs et de la coordination temps réel (GFL/GFM, statismes, transitions).
  - **Devoir 3 (40% — Module 3)** : Rapport de synthèse (maximum **9 pages**, valant 25%) et **défense orale individuelle / interrogations techniques** (valant 15%) sur la prévision, la planification et le dimensionnement optimal.
  - *Critères* : Exactitude de la modélisation physique et mathématique, faisabilité et optimalité des solutions, qualité de l'analyse critique et des graphiques, clarté et concision rédactionnelle, rigueur lors de la défense orale.

- **Deuxième session (Août / Septembre)** :
  - Dépôt des rapports de projets révisés et améliorés.
  - Examen oral individuel approfondi portant sur l'ensemble de la matière et la défense des projets (100% de la note ou combinaison avec les devoirs réussis).

---

## 6. Supports de Cours et Références Bibliographiques

- **Dépôt GitHub du cours** : [https://github.com/bcornelusse/ELEN0445-microgrids](https://github.com/bcornelusse/ELEN0445-microgrids) (transparents de cours Beamer, énoncés et scripts Python d'illustration).
- **Plateforme eCampus** : Annonces, jeux de données, remise des devoirs et grilles d'évaluation.
- **Ouvrage de référence recommandé** :
  - A. Kwasinski, W. Weaver, R. Balog, *Microgrids and other local area power and energy networks*, Cambridge University Press, 2016.
- **Lectures complémentaires** :
  - A. Yazdani, R. Iravani, *Voltage-Sourced Converters in Power Systems*, IEEE Press / Wiley, 2010.
  - N. Mohan, T. M. Undeland, W. P. Robbins, *Power Electronics: Converters, Applications, and Design*, Wiley.
  - B. Cornélusse et al., *"Efficient management of a connected microgrid in Belgium"*, CIRED 2017 (projet MeryGrid).

---

## 7. Remarques Organisationnelles et Modifications Apportées au Cours

- **Quadrimestre** : Le cours est dispensé au **deuxième quadrimestre (Q2 - de février à mai)**.
- **Évolution récente** :
  - Restructuration claire en trois modules non redondants : Module 1 orienté système (`1_intro`, `2_architectures`, `3_power_sources`, `4_storage`), Module 2 complet sur les convertisseurs et la commande temps réel (`5_dcdc_rectifiers_and_chargers`, `6_inverters_and_gfl_control`, `7_gfm_coordination_and_transitions`), et Module 3 autonome (`module3/` : simulateur causal `MicrogridSimulator`, prévision, MPC et dimensionnement en **Pyomo + HiGHS**).
- **Contact enseignant** : Prof. Bertrand Cornélusse (`bertrand.cornelusse@uliege.be`)  
- **Assistants** : Thomas Stegen (`thomas.stegen@uliege.be`), Clément Moureau (`clement.moureau@uliege.be`).
