export PYTHONPATH := src

.PHONY: help install fixtures download build demo-build dq app eval eval-oracle insights test

help:  ## list targets
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "  %-12s %s\n", $$1, $$2}'

install:  ## install Python dependencies
	pip install -r requirements.txt

fixtures:  ## generate synthetic CMS-format test data
	python scripts/make_fixtures.py

download:  ## download CMS datasets and reference documents
	python -m hpa.download

build:  ## stage + build warehouse + data-quality checks (real data)
	python -m hpa.pipeline all

demo-build: fixtures  ## same, on synthetic fixtures
	HPA_DATA_SOURCE=fixtures python -m hpa.pipeline all

dq:  ## run data-quality checks
	python -m hpa.pipeline dq

app:  ## start the Streamlit assistant
	streamlit run app/streamlit_app.py

eval:  ## evaluate the assistant with the configured LLM
	python -m hpa.eval.harness

eval-oracle:  ## check the harness scores a perfect assistant 40/40
	python -m hpa.eval.harness --provider oracle

insights:  ## compute candidate findings
	python -m hpa.insights

test:  ## run the test suite (needs local Postgres)
	pytest -q
