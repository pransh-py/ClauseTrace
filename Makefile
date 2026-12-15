SHELL := /bin/sh
CT_HOME ?= $(CURDIR)/.runtime
CT_MODELS ?= $(CT_HOME)/models
export CT_HOME CT_MODELS
PY := $(CT_HOME)/venv/bin/python
RUN ?= benchmark/results/$(shell date -u +%Y%m%dT%H%M%SZ)
RUN := $(RUN)
PORT ?= 8031
HOST ?= 127.0.0.1
DOCS ?= 1
EVAL_ENV = CT_HOME="$(CT_HOME)/evaluation" CT_GRAPH_PORT=17688 COMPOSE_PROJECT_NAME=clausetrace-eval
EVIDENCE_PORT ?= 17694
EVIDENCE_ENV = CT_HOME="$(CT_HOME)/lift-public/graph" CT_GRAPH_PORT=$(EVIDENCE_PORT) COMPOSE_PROJECT_NAME=clausetrace-scope
EVIDENCE_DIR ?= $(CT_MODELS)/scope-v2
.PHONY: eval-original evidence-dev evidence-graph evidence-train evidence-replay evidence-verify
.PHONY: setup models graph start serve stop test smoke eval eval-graph dev replay report audit browser edge workflow

setup: $(CT_HOME)/venv/.ready
$(CT_HOME)/venv/.ready: requirements.txt
	python3.13 -m venv "$(CT_HOME)/venv"
	"$(PY)" -m pip install --no-cache-dir -r requirements.txt
	@touch "$@"
models: setup
	"$(PY)" -m clausetrace.prepare
graph: setup
	"$(PY)" -m clausetrace.prepare --token-only
	docker compose up -d
	"$(PY)" -m clausetrace.health
start: models graph
	$(MAKE) serve
.PHONY: terms
terms: setup
	"$(PY)" -m clausetrace.terms
.PHONY: scorecard
scorecard: setup
	"$(PY)" -m scripts.scorecard
serve: terms scorecard
	"$(PY)" -m uvicorn clausetrace.web:app --host "$(HOST)" --port "$(PORT)" --workers 1 --no-access-log
stop:
	docker compose stop
test: agreement-deps
	"$(PY)" -m pytest -q tests benchmark/tests
eval-graph: models
	$(EVAL_ENV) "$(PY)" -m clausetrace.prepare --token-only
	$(EVAL_ENV) docker compose up -d
	$(EVAL_ENV) "$(PY)" -m clausetrace.health
smoke: eval-graph
	$(EVAL_ENV) "$(PY)" -m benchmark.run --split train --limit-docs "$(DOCS)" --output "$(RUN)"
dev: eval-graph
	$(EVAL_ENV) "$(PY)" -m benchmark.run --split dev --limit-docs "$(DOCS)" --output "$(RUN)"
evidence-graph: models
	$(EVIDENCE_ENV) "$(PY)" -m clausetrace.prepare --token-only
	$(EVIDENCE_ENV) docker compose up -d
	$(EVIDENCE_ENV) "$(PY)" -m clausetrace.health
evidence-train: models
	"$(PY)" -m benchmark.evidence.train "$(EVIDENCE_DIR)"
eval evidence-dev: evidence-train evidence-graph
	$(EVIDENCE_ENV) "$(PY)" -m benchmark.evidence.run --split $(if $(filter eval,$@),test,dev) --model "$(EVIDENCE_DIR)/scope.npz" --output "$(RUN)"
	"$(PY)" -m scripts.evidence_report "$(RUN)"
evidence-replay:
	"$(PY)" -m scripts.evidence_report "$(RUN)"
evidence-verify:
	"$(PY)" -m scripts.evidence_report --verify-pair benchmark/evidence/observed
eval-original: eval-graph
	"$(PY)" scripts/freeze.py --check
	$(EVAL_ENV) "$(PY)" -m benchmark.run --split test --output "$(RUN)"
	"$(PY)" -m scripts.report "$(RUN)"
	"$(PY)" -m scripts.inspector "$(RUN)"
	$(MAKE) workflow RUN="$(RUN)"
	"$(PY)" -m scripts.review_trace --out "$(RUN)/public-review.json"
	$(MAKE) diagnose RUN="$(RUN)"
ifeq ($(WITH_MODEL_STUDY),1)
	$(MAKE) model-study RUN="$(RUN)-dev-models"
endif

.PHONY: model-study model-replay model-report
model-study: eval-graph
	$(EVAL_ENV) "$(PY)" -m benchmark.model_study.run run "$(RUN)"
	$(MAKE) model-report RUN="$(RUN)"
model-replay:
	"$(PY)" -m benchmark.model_study.run replay "$(RUN)"
model-report:
	"$(PY)" -m scripts.model_report "$(RUN)"
.PHONY: laptop-check
laptop-check: graph models terms
	"$(PY)" -m scripts.laptop
.PHONY: review-trace
review-trace: graph
	"$(PY)" -m scripts.review_trace --out "$(RUN)/public-review.json"

workflow: graph
	@mkdir -p "$(RUN)"
	"$(PY)" -m scripts.workflow --out "$(RUN)/workflow.json"
replay:
ifneq ($(wildcard $(RUN)/registration.json),)
	"$(PY)" -m benchmark.evidence.run --audit --output "$(RUN)"
else
	"$(PY)" -m benchmark.run --replay "$(RUN)"
endif
report:
ifneq ($(wildcard $(RUN)/registration.json),)
	$(MAKE) evidence-replay RUN="$(RUN)"
else
	"$(PY)" -m scripts.report "$(RUN)"
endif
browser:
	CT_SITE="http://$(HOST):$(PORT)/" node tests/overview.cjs
	CT_SITE="http://$(HOST):$(PORT)/" node tests/scorecard.cjs
	CT_SITE="http://$(HOST):$(PORT)/" node tests/browser.cjs
	CT_SITE="http://$(HOST):$(PORT)/" node tests/brief.cjs
	CT_SITE="http://$(HOST):$(PORT)/" node tests/product.cjs
	CT_SITE="http://$(HOST):$(PORT)/" node tests/product-integrity.cjs
	CT_SITE="http://$(HOST):$(PORT)/" node tests/batch.cjs
	@if [ -z "$$CT_SKIP_MODEL" ]; then CT_SITE="http://$(HOST):$(PORT)/" node tests/terms-browser.cjs && CT_SITE="http://$(HOST):$(PORT)/" node tests/interrupt-claim.cjs; fi
audit:
	"$(PY)" scripts/freeze.py --check
	"$(PY)" -m benchmark.evidence.protocol

EDGE_ENV = CT_HOME="$(CT_HOME)/demo" CT_GRAPH_PORT=17689 COMPOSE_PROJECT_NAME=clausetrace-public
EDGE_PORT ?= 8032
edge: models scorecard
	$(EDGE_ENV) "$(PY)" -m clausetrace.terms
	$(EDGE_ENV) "$(PY)" -m clausetrace.prepare --token-only
	$(EDGE_ENV) docker compose up -d
	$(EDGE_ENV) "$(PY)" -m clausetrace.health
	$(EDGE_ENV) "$(PY)" -m uvicorn clausetrace.edge:app --host 127.0.0.1 --port "$(EDGE_PORT)" --workers 1 --no-proxy-headers --no-access-log --no-server-header --limit-concurrency 24 --ws none

.PHONY: isolation durable package inspect
inspect:
ifneq ($(wildcard $(RUN)/registration.json),)
	$(MAKE) evidence-replay RUN="$(RUN)"
else
	"$(PY)" -m scripts.inspector "$(RUN)"
endif
isolation: setup
	"$(PY)" -m clausetrace.prepare --token-only
	"$(PY)" -m scripts.isolation
durable: setup
	"$(PY)" -m clausetrace.prepare --token-only
	"$(PY)" -m scripts.durable
package: setup
	"$(PY)" -m scripts.package $(if $(wildcard benchmark/official/summary.json),--official,)

.PHONY: stage
stage: setup
	"$(PY)" -m scripts.stage "$(RUN)"
	"$(PY)" -m scripts.package --official
	"$(PY)" -m scripts.scorecard

.PHONY: outage
outage: setup
	node tests/outage.cjs

.PHONY: responsiveness
responsiveness: models terms
	"$(PY)" -m scripts.responsiveness

.PHONY: diagnose
diagnose: setup
	"$(PY)" -m scripts.diagnose "$(RUN)"

.PHONY: compatibility preview-lab team-lab lifetime
compatibility:
	CT_SITE="http://$(HOST):$(PORT)/" node tests/compat.cjs

preview-lab: setup
	"$(PY)" -m tests.test_comparisons
	CT_SITE="http://$(HOST):$(PORT)/" "$(PY)" -m scripts.preview_lab

team-lab: setup
	"$(PY)" -m scripts.team_lab

lifetime:
	CT_SITE="http://$(HOST):$(PORT)/" node tests/lifetime.cjs

.PHONY: crash-lab judge
crash-lab: setup
	"$(PY)" -m scripts.crash_lab --timeout 3
judge:
	@mkdir -p .local/notebook
	jupyter nbconvert --to notebook --execute notebooks/ClauseTrace_Judges_Tour.ipynb --output ClauseTrace_Judges_Tour.executed.ipynb --output-dir .local/notebook

.PHONY: graph-recovery
graph-recovery: setup
	"$(PY)" -m scripts.graph_recovery

.PHONY: agreement-deps local check-agreements
agreement-deps: setup
	"$(PY)" -m pip install --disable-pip-version-check -r requirements-agreements.txt
local: agreement-deps evidence-train graph terms scorecard local-ocr
	CT_AGREEMENTS=1 "$(PY)" -m uvicorn clausetrace.web:app --host 127.0.0.1 --port "$(PORT)" --workers 1 --no-access-log --no-proxy-headers --ws none
check-agreements: agreement-deps
	"$(PY)" -m pytest -q tests/test_agreements*.py tests/test_contract_impact.py tests/test_web_reader.py
	CT_SITE="http://127.0.0.1:$(PORT)/" node tests/agreements.cjs
	CT_SITE="http://127.0.0.1:$(PORT)/" node tests/impact.cjs
	CT_SITE="http://127.0.0.1:$(PORT)/" node tests/upload-reader.cjs

.PHONY: local-ocr agreement-replay
local-ocr: setup
	@if [ "$$(uname)" = Darwin ] && command -v swiftc >/dev/null; then \
		if [ ! -e "$(CT_HOME)/libClauseOCR.dylib" ] || [ scripts/LocalOCR.swift -nt "$(CT_HOME)/libClauseOCR.dylib" ]; then \
			swiftc -emit-library -o "$(CT_HOME)/libClauseOCR.dylib" scripts/LocalOCR.swift; \
		fi; \
	fi
agreement-replay: agreement-deps
	"$(PY)" -m scripts.verify_agreements --port "$(PORT)" --ask
	"$(PY)" -m scripts.check_agreement_lifetime --port "$(PORT)"

.PHONY: eval-agreements
eval-agreements: agreement-deps
	@test -n "$(PLAN)" && test -n "$(SOURCES)" || (echo "Provide PLAN and SOURCES for public NDA inputs"; exit 2)
	"$(PY)" -m scripts.run_agreement_set "$(PLAN)" "$(SOURCES)" "$(RUN)" --port "$(PORT)"
	"$(PY)" -m scripts.compare_agreement_readers collect "$(RUN)" "$(SOURCES)"
	"$(PY)" -m scripts.compare_agreement_readers score "$(RUN)"
