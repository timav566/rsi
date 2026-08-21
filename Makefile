.PHONY: bootstrap test lint check smoke two-moons-calibrate modal-setup modal-smoke modal-qwen-smoke

bootstrap:
	python3 -m venv .venv
	.venv/bin/python -m pip install --upgrade pip
	.venv/bin/python -m pip install -e '.[dev,modal]'

test:
	PYTHONPATH=src python3 -m unittest discover -s tests -v

lint:
	.venv/bin/ruff check .

check: lint test

smoke:
	PYTHONPATH=src python3 -m researchgym.cli validate tasks/smoke_lr
	PYTHONPATH=src python3 -m researchgym.cli run tasks/smoke_lr \
		--param learning_rate=0.03 --param seed=7

two-moons-calibrate:
	PYTHONPATH=src python3 -m benchmarks.two_moons.calibrate

modal-setup:
	.venv/bin/python -m modal setup

modal-smoke:
	.venv/bin/python -m modal run -m infra.modal.environment --learning-rate 0.03 --seed 7

modal-qwen-smoke:
	.venv/bin/python -m modal run -m infra.modal.qwen_smoke
