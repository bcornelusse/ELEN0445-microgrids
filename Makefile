PYTHON := .venv/bin/python
PYTEST := .venv/bin/pytest

SLIDE_DECKS := \
	1_intro_and_organization \
	2_architectures \
	3_power_sources \
	4_storage \
	5_dcdc_rectifiers_and_chargers \
	6_inverters_and_gfl_control \
	7_gfm_coordination_and_transitions \
	opt_1_intro \
	opt_2_RT \
	opt_3_forecasting \
	opt_4_planning \
	opt_5_sizing

.PHONY: all figs slides sim test clean

all: test sim slides

figs:
	$(PYTHON) slides/3_power_sources/generate_figures.py
	$(PYTHON) slides/5_dcdc_rectifiers_and_chargers/generate_figures.py
	$(PYTHON) slides/6_inverters_and_gfl_control/generate_figures.py

slides:
	@for d in $(SLIDE_DECKS); do \
		echo "=== Compiling slides/$$d/$$d.tex ==="; \
		(cd slides/$$d && latexmk -pdf -interaction=nonstopmode $$d.tex >/dev/null && latexmk -c $$d.tex >/dev/null && rm -f $$d.bbl $$d.bcf $$d.run.xml $$d.blg $$d.nav $$d.snm $$d.vrb) || exit 1; \
	done

sim:
	$(PYTHON) examples/mod2_dcdc_and_droop_demo.py
	$(PYTHON) examples/mod2_inverter_control_demo.py
	$(PYTHON) module3/solutions/stage1_realtime_control.py
	$(PYTHON) module3/solutions/stage2_forecasting.py
	$(PYTHON) module3/solutions/stage3_planning_mpc.py
	$(PYTHON) module3/solutions/stage4_sizing.py

test:
	$(PYTEST) module3/tests -v

clean:
	@for d in $(SLIDE_DECKS); do \
		(cd slides/$$d && latexmk -c $$d.tex >/dev/null 2>&1 || true; rm -f $$d.bbl $$d.bcf $$d.run.xml $$d.blg $$d.nav $$d.snm $$d.vrb); \
	done
	find . -type d \( -name "__pycache__" -o -name ".pytest_cache" -o -name ".ipynb_checkpoints" \) -exec rm -rf {} +
