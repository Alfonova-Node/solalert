.PHONY: install test run docker

install:
	python3 -m venv .venv
	.venv/bin/pip install -r requirements.txt pytest

test:
	.venv/bin/python -m pytest -q

run:
	.venv/bin/python run.py

docker:
	docker compose up -d --build
