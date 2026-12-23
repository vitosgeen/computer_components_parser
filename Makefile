MAIN_VENV_PYTHON = $(shell dirname "$$(git rev-parse --path-format=absolute --git-common-dir)")/venv/bin/python

# activate virtual environment
activate-venv:
	@echo "Activating virtual environment"
	source venv/bin/activate

# parser manufacture, example: make run ARGS=asus
# collects into the manufacturer's own file (asus.db); different manufacturers can run at the same time
run: 
	@echo "Running the parser"
	python main.py -m ${ARGS}

# bring the collected data into database.db (the API's database) and rebuild the part tables:
# make sync ARGS=asus for one manufacturer, make sync for every one that has a file
sync:
	python sync.py $(if ${ARGS},-m ${ARGS})

# graphics cards of a manufacturer, collected into asus-graphics-cards.db: make run-videocards ARGS=asus
# a trial with five cards of each chip brand: make run-videocards ARGS="asus --limit 5"
# (uses venv of the main folder, so it works from a git worktree and without activating venv)
run-videocards:
	@$(or $(wildcard $(MAIN_VENV_PYTHON)),python) graphics_cards.py -m $(or ${ARGS},asus)

# power supplies of a manufacturer, collected into asus-power-supplies.db: make run-powersupplies ARGS=asus
run-powersupplies:
	@$(or $(wildcard $(MAIN_VENV_PYTHON)),python) power_supplies.py -m $(or ${ARGS},asus)

# cases of a manufacturer, collected into asus-cases.db: make run-cases ARGS=asus
run-cases:
	@$(or $(wildcard $(MAIN_VENV_PYTHON)),python) cases.py -m $(or ${ARGS},asus)

# CPU coolers of a manufacturer, collected into asus-coolers.db: make run-coolers ARGS=asus
run-coolers:
	@$(or $(wildcard $(MAIN_VENV_PYTHON)),python) coolers.py -m $(or ${ARGS},asus)

# read the fields of graphics cards, power supplies, cases and coolers again from the stored spec pages (no crawling)
recompute-parts:
	@$(or $(wildcard $(MAIN_VENV_PYTHON)),python) recompute_parts.py

# parser manufacture for all
run-all:
	@echo "Running the parser"
	python main.py -m asus
	python main.py -m asrock
	python main.py -m gigabyte
	python main.py -m msi
	python main.py -m biostar
	python main.py -m evga
	python main.py -m colorful
	python main.py -m galax
	python sync.py

run-api:
	python api/main.py

# rebuild cpus / memories / storage_devices and their links from the stored support lists (no crawling)
build-entities:
	python build_entities.py

# script to clear Python cache
clear-pycache:
	@echo "Clearing pycache"
	./pyclean.sh

# clear cache and downloads
clear-cache-all:
	@echo "Clearing cache and downloads"
	rm -rf cache/*
	rm -rf downloads/*
# clear cache and downloads for old files only, for example files that are older than 1 day
clear-cache-old-files:
	@echo "Clearing cache and downloads"
	find cache/ -type f -mtime +1 -exec rm -f {} \;
	find downloads/ -type f -mtime +1 -exec rm -f {} \;