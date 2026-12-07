.PHONY: install test demo exec-demo viewer check clean
PY ?= python3
SOLC ?= $(PLAYOPS_SOLC)

install:
	$(PY) -m pip install -e "ingestion[dev]" -e "analyzer-engine[dev]" -e "world-engine[dev]" -e "execution-engine[dev]"

test:
	cd ingestion && $(PY) -m pytest -q
	cd analyzer-engine && $(PY) -m pytest -q
	cd world-engine && $(PY) -m pytest -q
	cd execution-engine && $(PY) -m pytest -q
	cd viewer && node --test tests/*.test.js

# Run the whole pipeline on the example projects and write artifacts to build/
demo:
	mkdir -p build
	for e in vault protocol; do \
	  playops-ingest examples/$$e -o build/$$e.manifest.json && \
	  playops-analyze build/$$e.manifest.json -o build/$$e.graph.json $(if $(SOLC),--solc $(SOLC)) && \
	  playops-world build/$$e.graph.json -o build/$$e.world.json ; \
	done

# Run the example scenarios on a real EVM (needs solc and anvil) and write traces to build/
exec-demo:
	mkdir -p build
	for s in basic reentrant; do playops-exec examples/scenarios/vault/$$s.scenario.json -o build/$$s.trace.json ; done

# Rebuild viewer/index.html from viewer/src and examples/*/world.json
viewer:
	$(PY) viewer/src/assemble.py

# CI guard: committed viewer and examples must be up to date
check: viewer
	git diff --exit-code viewer/index.html examples

clean:
	rm -rf build
