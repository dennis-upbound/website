# make sync ROUTING_DIR=<bench routing/>   copy the bench code, inputs and outputs from the bench repo
# make verify [CHAMPAGNE_DIR=...]           rerun the bench here, check results/, the charts and the post
# make sources                             copy the post's YAML blocks from the prototype's design doc (sources.yaml)
# make probes                              fetch the karpo probe vectors from S3 (pinned in probes.json)
# make projection                          projected savings and latency on our workload -> results/projection.json
# make features MODEL=<id> ROUTING_DIR=...  a decision_models.yaml entry's features on both pairs, then make results
# make results ROUTING_DIR=...              rerun the bench outputs on both pairs and refill the post's tables and charts
# make policy NAME=<entry>                 replay a policies.yaml entry over the main pair -> results/policies.json
# the frozen pair's bench dir (2,348 items) and the full-size second pair's (9,095 items): data and features
FROZEN_DIR = $(ROUTING_DIR)/scale-n2348
SCALED_DIR = $(ROUTING_DIR)/scale2
# keep the laptop cool: 2 OpenMP/BLAS threads, and BENCH_WORKERS (default 2) processes
export OMP_NUM_THREADS = 2
# POST is the routers post, which fill.py fills; POSTS are both auto mode posts
POST = ../../content/blog/2026-12-14-auto-mode-routers/index.mdx
POSTS = ../../content/blog/2026-12-07-auto-mode-on-modelplane/index.mdx $(POST)
CODE = decision_models.yaml features.py fit.py cv.py nines.py stack.py waffle.py lost.py policy_bench.py threshold_transfer.py cpu_features.py splits.jsonl PAIR.md
DATA = items.jsonl release-Qwen2.5-Coder-7B-Instruct-gpt-5-chat.jsonl release-deepseek-v3.1-terminus-gpt-5.jsonl prompts.jsonl
# cpu routers, then every registry entry
FEATURES = features bge sr bert-ft $(shell sed -n "s/^  - id: //p" decision_models.yaml)
RESULTS = results.json table.md cv.json cv.md pair-candidates.json pair-candidates.md threshold-transfer.json threshold-transfer.md nines.json nines.md old-pair-truncated/results.json old-pair-truncated/table.md second-pair-n9095/nines.json second-pair-n9095/nines.md second-pair-n9095/cv.json second-pair-n9095/cv.md second-pair-n9095/threshold-transfer.json second-pair-n9095/threshold-transfer.md second-pair-n9095/learning-curve.json second-pair-n9095/learning-curve.svg second-pair-n9095/checker.json second-pair-n9095/lost.json waffle.json policies.json

.PHONY: sync verify projection probes features results policy sources
sync:
	@test -n "$(ROUTING_DIR)" || (echo "set ROUTING_DIR" && exit 1)
	for f in $(CODE); do cp "$(ROUTING_DIR)/$$f" .; done
	cp "$(ROUTING_DIR)/../automode/policy.py" "$(ROUTING_DIR)/../automode/policies.yaml" .
	# config without the private serving details (control plane, the decision_models block features_dm.py reads)
	sed -E -e '/^control_plane:/d' -e '/^decision_models:/,/^$$/d' "$(ROUTING_DIR)/config.yaml" > config.yaml
	mkdir -p data features results/old-pair-truncated results/second-pair-n9095
	for f in $(DATA); do gzip -9nc "$(ROUTING_DIR)/data/$$f" > "data/$$f.gz"; done
	for f in $(FEATURES); do test ! -f "$(FROZEN_DIR)/features/$$f.jsonl" || gzip -9nc "$(FROZEN_DIR)/features/$$f.jsonl" > "features/$$f.jsonl.gz"; done
	for f in $(RESULTS); do cp "$(ROUTING_DIR)/results/$$f" "results/$$f"; done
	$(MAKE) probes

probes:
	uv run -q fetch_probes.py

sources:
	uv run -q sources.py --write

verify: probes
	CHAMPAGNE_DIR="$(CHAMPAGNE_DIR)" uv run -q verify.py
	@# Vale's config skips .mdx, so lint a .md copy of each post
	t=$$(mktemp -d) && for p in $(POSTS); do cp $$p $$t/$$(basename $$(dirname $$p)).md; done && vale --config $(HOME)/.config/vale-ai-tells/.vale.ini $$t/*.md

policy:
	@test -n "$(NAME)" || (echo "set NAME to a policies.yaml entry" && exit 1)
	uv run -q policy_bench.py $(NAME)

projection:
	uv run -q projection/project.py

features:
	@test -n "$(MODEL)" -a -n "$(ROUTING_DIR)" || (echo "set MODEL and ROUTING_DIR" && exit 1)
	cp decision_models.yaml features.py "$(ROUTING_DIR)/"
	cd "$(ROUTING_DIR)" && for d in "$(FROZEN_DIR)" "$(SCALED_DIR)"; do BENCH_DIR="$$d" uv run -q features.py $(MODEL) || exit 1; done
	gzip -9nc "$(FROZEN_DIR)/features/$(MODEL).jsonl" > "features/$(MODEL).jsonl.gz"
	$(MAKE) results

results: probes
	@test -n "$(ROUTING_DIR)" || (echo "set ROUTING_DIR" && exit 1)
	for s in fit.py cv.py threshold_transfer.py nines.py cascade.py policy_bench.py; do uv run -q $$s > /dev/null || exit 1; done
	BENCH_DIR="$(SCALED_DIR)" uv run -q nines.py > /dev/null && BENCH_DIR="$(SCALED_DIR)" uv run -q stack.py
	uv run -q waffle.py
	BENCH_DIR="$(SCALED_DIR)" uv run -q cascade.py > /dev/null && BENCH_DIR="$(SCALED_DIR)" uv run -q lost.py
	for f in nines.json nines.md learning-curve.json learning-curve.svg checker.json lost.json; do cp "$(SCALED_DIR)/results/$$f" results/second-pair-n9095/; done
	uv run -q charts/concepts.py > /dev/null
	for f in router-sees lost; do cp results/$$f.svg results/$$f.png results/$$f.csv ../../public/blog/auto-mode-on-modelplane/; done
	uv run -q charts/fill.py --bench results --post $(POST) --assets ../../public/blog/auto-mode-on-modelplane
