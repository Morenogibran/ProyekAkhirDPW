.PHONY: setup lint test pipeline up down trigger fail-demo sample

setup:
	python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt -r requirements-dev.txt

lint:
	ruff check . && ruff format --check .

test:
	pytest tests/unit tests/data_quality -v

pipeline:
	python -m src.pipeline

sample:
	python scripts/make_sample.py --n-orders 3000

up:
	mkdir -p data logs reports && docker compose up -d --build

down:
	docker compose down

trigger:
	docker compose exec -T airflow-scheduler airflow dags trigger olist_delivery_pipeline

fail-demo:
	bash scripts/failure_demo.sh
