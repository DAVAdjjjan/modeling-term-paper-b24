PY    := .venv/bin/python
STAMP := .venv/.installed

.DEFAULT_GOAL := help
.PHONY: help install test lint verification conditions anova regression optimization \
        proposals performance experiments figures paper all clean

help:
	@echo "make install       - створити .venv і встановити пакет з залежностями"
	@echo "make test          - автоматичні тести"
	@echo "make lint          - перевірка стилю коду (ruff)"
	@echo "make verification  - верифікація алгоритму → results/verification.json"
	@echo "make experiments   - експерименти 1-5 і пробні запуски → results/*.json"
	@echo "make performance   - лише експеримент 5 (запускати на ненавантаженому комп'ютері)"
	@echo "make figures       - рисунки, таблиці й числа для записки → paper/"
	@echo "make paper         - пояснювальна записка → paper/build/*.pdf"
	@echo "make all           - усе разом"

install: $(STAMP)

$(STAMP): pyproject.toml
	uv venv --allow-existing .venv
	uv pip install --python $(PY) -e ".[dev]"
	@touch $@

test: $(STAMP)
	$(PY) -m pytest -q

lint: $(STAMP)
	.venv/bin/ruff check src tests paper/tools
	.venv/bin/ruff format --check src tests paper/tools

verification: $(STAMP)
	$(PY) -m study.verification

# Експеримент 1 визначає умови, за якими проводяться всі інші.
conditions: $(STAMP)
	$(PY) -m study.run_conditions

anova regression optimization proposals performance: $(STAMP)
	$(PY) -m study.$@

# Послідовно: експерименти 2-5 беруть умови з результату експерименту 1.
experiments: $(STAMP)
	$(PY) -m study.run_conditions
	$(PY) -m study.anova
	$(PY) -m study.regression wide
	$(PY) -m study.regression main
	$(PY) -m study.optimization
	$(PY) -m study.proposals
	$(PY) -m study.performance

figures: $(STAMP)
	PYTHONPATH=paper $(PY) -m tools.concept_diagrams
	PYTHONPATH=paper $(PY) -m tools.petri_diagrams
	PYTHONPATH=paper $(PY) -m tools.uml_diagrams
	PYTHONPATH=paper $(PY) -m tools.figures
	PYTHONPATH=paper $(PY) -m tools.snippets
	PYTHONPATH=paper $(PY) -m tools.cli_output
	PYTHONPATH=paper $(PY) -m tools.tables

paper: figures
	cd paper && just all && just check

all: test verification experiments paper

clean:
	rm -rf paper/build
