PYTHON ?= python

.PHONY: setup data train simulate evaluate test verify all profile copilot evidence quick

setup:
	$(PYTHON) scripts/tasks.py setup

data:
	$(PYTHON) scripts/tasks.py data

train:
	$(PYTHON) scripts/tasks.py train

simulate:
	$(PYTHON) scripts/tasks.py simulate

quick:
	$(PYTHON) scripts/tasks.py evaluate --quick

copilot evidence:
	$(PYTHON) scripts/tasks.py $@

evaluate:
	$(PYTHON) scripts/tasks.py evaluate

test:
	$(PYTHON) scripts/tasks.py test

verify:
	$(PYTHON) scripts/tasks.py verify

all:
	$(PYTHON) scripts/tasks.py all

profile:
	$(PYTHON) scripts/tasks.py profile

.PHONY: topic
topic:
	$(PYTHON) scripts/tasks.py topic "$(QUERY)"
.PHONY: replay
replay:
	$(PYTHON) scripts/tasks.py replay

.PHONY: final
final:
	$(PYTHON) scripts/tasks.py verify --final

.PHONY: watch
watch:
	$(PYTHON) scripts/tasks.py watch

.PHONY: pilot
pilot:
	$(PYTHON) scripts/tasks.py pilot

.PHONY: observations adapted
observations adapted:
	$(PYTHON) scripts/tasks.py $@

.PHONY: rehearse physics visuals
rehearse physics visuals:
	$(PYTHON) scripts/tasks.py $@

.PHONY: blackout kernel dispatch forecast dev-data
blackout kernel dispatch forecast dev-data:
	$(PYTHON) scripts/tasks.py $@
.PHONY: dev-train dev-evaluate
dev-train dev-evaluate:
	$(PYTHON) scripts/tasks.py $@
.PHONY: causality dashboard studies demo review regenerate edge-adaption conventions
causality dashboard studies demo review regenerate edge-adaption conventions:
	$(PYTHON) scripts/tasks.py $@

.PHONY: verify-full
verify-full:
	$(PYTHON) scripts/tasks.py verify --full
