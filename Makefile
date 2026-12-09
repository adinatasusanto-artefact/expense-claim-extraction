PY := app/.venv/bin/python3

.PHONY: setup run test check-gemini template samples

setup:
	python3 -m venv app/.venv
	$(PY) -m pip install --quiet --upgrade pip
	$(PY) -m pip install --quiet -r app/requirements.txt
	@test -f app/.env || cp app/.env.example app/.env
	@echo "Setup done. Put your Gemini API key in app/.env, then run: make run"

run:
	cd app && .venv/bin/python3 -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload

test:
	cd app && .venv/bin/python3 -m pytest -q

check-gemini:
	cd app && .venv/bin/python3 ../tools/check_gemini.py

template:
	$(PY) tools/make_template.py

samples:
	$(PY) tools/make_sample_receipts.py
