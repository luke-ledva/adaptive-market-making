PY ?= .venv/bin/python

.PHONY: install test lint typecheck validate demo results dashboard clean

install:
	uv venv --python 3.12 .venv
	uv pip install --python $(PY) -e ".[dev,dashboard]"

test:
	$(PY) -m pytest -q

lint:
	$(PY) -m ruff check src tests scripts

typecheck:
	$(PY) -m mypy src/amm

validate:
	$(PY) scripts/validate_simulator.py --paths 100000 --boot 1000

demo:
	$(PY) -c "import sys; sys.path.insert(0,'src'); from amm.glft import glft_value_ce; from amm.params import MarketParams; print('analytic GLFT CE (gamma=0.1, Q=10):', round(glft_value_ce(0.1, MarketParams(), 10, 1.0), 3))"

results:
	@echo "Corrected A6 results: RESULTS.md and results/a6/; regenerate via scripts/evaluate_a6.py."

dashboard:
	$(PY) -m streamlit run dashboard/app.py --server.headless true --server.port 8501

clean:
	rm -rf .pytest_cache .mypy_cache .ruff_cache
