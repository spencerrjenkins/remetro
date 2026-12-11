# remetro — reproducible pipeline.  `make all` rebuilds everything from raw data.
# One region per invocation: `make all REGION=bayarea` (default dc).  Outputs go to
# data/processed/<region>/ and outputs/<region>/.
PY ?= python
REGION ?= dc
CFG ?= configs/$(REGION).yaml

.PHONY: install data model optimize benchmark evaluate export web paper all quick test lint bench clean-outputs

install:            ## create the environment (uv recommended)
	uv venv --python 3.12 && uv pip install -e ".[dev]"
	cd web && npm ci

data:               ## download raw data (with provenance) and build zones, demand, networks
	$(PY) -m remetro fetch --config $(CFG)
	$(PY) -m remetro zones --config $(CFG)
	$(PY) -m remetro demand --config $(CFG)
	$(PY) -m remetro commute-shed --config $(CFG)
	$(PY) -m remetro baseline --config $(CFG)
	$(PY) -m remetro runtime --config $(CFG)
	$(PY) -m remetro candidates --config $(CFG)
	$(PY) -m remetro reference --config $(CFG)

model:              ## estimate and validate the mode-choice model
	$(PY) -m remetro calibrate --config $(CFG)

optimize:           ## all scenarios × algorithms × seeds (≈1 h on 8 cores)
	$(PY) -m remetro optimize --config $(CFG)

benchmark:          ## optimizers on the Mandl / Mumford UTRP instances (validation against the literature)
	$(PY) -m remetro benchmark --config $(CFG)

evaluate:           ## evaluate designs with uncertainty, then the sensitivity analysis
	$(PY) -m remetro evaluate --config $(CFG)
	$(PY) -m remetro sensitivity --config $(CFG)

export:             ## web bundle, GTFS feeds, figures, tables
	$(PY) -m remetro export --config $(CFG)

web:                ## build the static site into web/dist
	cd web && npm run build

paper:              ## build paper/main.pdf (Washington case study; numbers from outputs/dc/tables/numbers.tex)
	cd paper && pdflatex -interaction=nonstopmode main.tex && bibtex main && pdflatex -interaction=nonstopmode main.tex && pdflatex -interaction=nonstopmode main.tex

all: data model optimize benchmark evaluate export web paper

quick:              ## smoke test of the downstream pipeline (minutes)
	$(PY) -m remetro optimize --quick --config $(CFG)
	$(PY) -m remetro evaluate --config $(CFG) --draws 50
	$(PY) -m remetro export --config $(CFG)

test:
	$(PY) -m pytest -q

lint:
	ruff check src tests && ruff format --check src tests
	cd web && npm run typecheck

bench:              ## evaluation-speed benchmark (see docs/PERFORMANCE.md)
	$(PY) -m remetro.bench --config $(CFG)

clean-outputs:
	rm -rf $(addprefix outputs/$(REGION)/,optimization evaluation networks figures tables gtfs)
