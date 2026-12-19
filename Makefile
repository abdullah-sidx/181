PYTHON ?= python

.PHONY: setup data train simulate evaluate test verify all profile

setup:
	$(PYTHON) scripts/tasks.py setup

data:
	$(PYTHON) scripts/tasks.py data

train:
	$(PYTHON) scripts/tasks.py train

simulate:
	$(PYTHON) scripts/tasks.py simulate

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
