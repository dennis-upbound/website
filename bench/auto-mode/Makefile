# make sync ROUTING_DIR=<bench routing/>   copy the bench code, inputs and outputs from the bench repo
# make verify [CHAMPAGNE_DIR=...]           rerun the bench here, check results/, the charts and the post
# make probes                              fetch the karpo probe vectors from S3 (pinned in probes.json)
# make projection                          projected savings and latency on our workload -> results/projection.json
CODE = fit.py cv.py nines.py stack.py threshold_transfer.py cpu_features.py splits.jsonl PAIR.md
DATA = items.jsonl release-Qwen2.5-Coder-7B-Instruct-gpt-5-chat.jsonl release-deepseek-v3.1-terminus-gpt-5.jsonl prompts.jsonl
FEATURES = features bge sr bert-ft karpo-4b otel-26b openai-luna
RESULTS = results.json table.md cv.json cv.md pair-candidates.json pair-candidates.md threshold-transfer.json threshold-transfer.md nines.json nines.md old-pair-truncated/results.json old-pair-truncated/table.md second-pair-n9095/nines.json second-pair-n9095/nines.md second-pair-n9095/cv.json second-pair-n9095/cv.md second-pair-n9095/threshold-transfer.json second-pair-n9095/threshold-transfer.md second-pair-n9095/learning-curve.json second-pair-n9095/learning-curve.svg

.PHONY: sync verify projection probes
sync:
	@test -n "$(ROUTING_DIR)" || (echo "set ROUTING_DIR" && exit 1)
	for f in $(CODE); do cp "$(ROUTING_DIR)/$$f" .; done
	# config without the private serving details (deployments, control plane, key paths)
	sed -E -e '/^control_plane:/d' -e 's/, (deployment|key_file): [^,}]*//g' -e 's/ *# served on .*$$//' \
	  "$(ROUTING_DIR)/config.yaml" > config.yaml
	mkdir -p data features results/old-pair-truncated results/second-pair-n9095
	for f in $(DATA); do gzip -9nc "$(ROUTING_DIR)/data/$$f" > "data/$$f.gz"; done
	for f in $(FEATURES); do gzip -9nc "$(ROUTING_DIR)/features/$$f.jsonl" > "features/$$f.jsonl.gz"; done
	for f in $(RESULTS); do cp "$(ROUTING_DIR)/results/$$f" "results/$$f"; done
	$(MAKE) probes

probes:
	uv run -q fetch_probes.py

verify: probes
	CHAMPAGNE_DIR="$(CHAMPAGNE_DIR)" uv run -q verify.py
	@# Vale's config skips .mdx, so lint a .md copy of the post
	t=$$(mktemp -d) && cp ../../content/blog/2026-12-07-auto-mode-on-modelplane/index.mdx $$t/post.md && vale --config $(HOME)/.config/vale-ai-tells/.vale.ini $$t/post.md

projection:
	uv run -q projection/project.py
