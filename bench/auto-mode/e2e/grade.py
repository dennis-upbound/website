"""Grades one prediction with the official swebench harness (no model calls), in the working directory.

    python grade.py PREDICTIONS.json RUN_ID INSTANCE_ID

Uses the prebuilt x86_64 images from Docker Hub (namespace swebench), the same images the Inspect harness
uses; on an arm64 Mac they run under emulation. swebench would otherwise pick arm64 images, which cover
only part of the dataset.
"""
import platform, sys

platform.machine = lambda: "x86_64"
from swebench.harness.run_evaluation import main  # noqa: E402

preds, run_id, iid = sys.argv[1:]
main(dataset_name="princeton-nlp/SWE-bench_Verified", split="test", instance_ids=[iid], predictions_path=preds,
     max_workers=1, force_rebuild=False, cache_level="instance", clean=False, open_file_limit=4096, run_id=run_id,
     timeout=1800, namespace="swebench", rewrite_reports=False, modal=False)
