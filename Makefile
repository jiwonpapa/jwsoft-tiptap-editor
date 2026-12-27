SHELL := /bin/bash
HARNESS_PYTHON ?= .venv/bin/python
HARNESS = $(HARNESS_PYTHON) -m harness.jw_harness
export HARNESS_PYTHON

.PHONY: bootstrap doctor check build test integration-check parity-evidence parity-gate package license-check license-evidence reproducible-package release-candidate-evidence release-candidate-check stable-readiness-gate release-check deploy-plan deploy clean
.PHONY: governance-check audit browser-check clean-apply version-check

bootstrap:
	python3 -m venv .venv
	$(HARNESS_PYTHON) -m pip install -r harness/requirements-dev.txt
	npm ci
	COMPOSER_ROOT_VERSION=$$(node -p "require('./package.json').version") composer install --no-interaction --prefer-dist
	$(MAKE) hooks

.PHONY: hooks local-verify
hooks:
	python3 -m harness.jw_harness.local_validation install

local-verify:
	./scripts/local-verify.sh

doctor:
	./scripts/doctor.sh

check:
	$(HARNESS) check

governance-check:
	$(HARNESS) governance

version-check:
	$(HARNESS) version-check

audit:
	$(HARNESS) audit

browser-check:
	$(HARNESS) browser

.PHONY: g7-browser-check
g7-browser-check:
	$(HARNESS) g7-browser --host "$(G7_ROOT)" --base "$(G7_BASE_URL)"

build:
	npm run build

test:
	npm run test:unit

integration-check:
	./scripts/integration-check.sh

parity-gate:
	./scripts/parity-gate.sh

parity-evidence:
	php tests/php/parity_corpus_test.php
	$(HARNESS_PYTHON) -m harness.jw_harness.performance_budget
	$(HARNESS_PYTHON) -m harness.jw_harness.supply_chain
	$(HARNESS_PYTHON) -m harness.jw_harness.parity_evidence

package:
	./scripts/package.sh

license-check:
	$(HARNESS_PYTHON) -m harness.jw_harness.license_audit

reproducible-package: build
	$(HARNESS_PYTHON) -m harness.jw_harness.reproducibility

license-evidence: reproducible-package
	$(HARNESS_PYTHON) -m harness.jw_harness.license_audit --artifact

release-candidate-evidence:
	$(HARNESS_PYTHON) -m harness.jw_harness.candidate_evidence

release-candidate-check:
	$(MAKE) audit
	$(MAKE) check
	$(MAKE) build
	$(MAKE) integration-check
	$(MAKE) reproducible-package
	$(MAKE) license-evidence
	$(MAKE) parity-evidence
	$(MAKE) parity-gate
	$(MAKE) release-candidate-evidence

stable-readiness-gate:
	$(HARNESS_PYTHON) -m harness.jw_harness.readiness

release-check: parity-gate stable-readiness-gate

deploy-plan:
	./scripts/deploy.sh "$(ENV)" --plan

deploy:
	@if [ "$(APPLY)" != "1" ]; then echo "APPLY=1 이 필요합니다."; exit 1; fi
	./scripts/deploy.sh "$(ENV)" --apply

clean:
	$(HARNESS) clean

clean-apply:
	$(HARNESS) clean --apply
