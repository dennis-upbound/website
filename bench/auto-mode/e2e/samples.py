"""Writes samples.txt: 100 SWE-bench Verified ids, stratified by repo, drawn with seed 0. A run takes the first n.

Repos are those whose x86_64 eval image on Docker Hub is at most 1.3 GB (checked 2026-12-07), except
psf/requests: its tests call httpbin.org, so they fail even with the gold patch in a sandbox that reaches
only the proxy. That leaves pytest, pylint, flask, sympy, sphinx, astropy, django and seaborn
(matplotlib, scikit-learn and xarray have larger images). Each repo's ids are shuffled with seed 0 and
dealt round robin, so any prefix spreads over the repos; repos with few tasks (flask 1, seaborn 2) run out
first. Check the scorer on a prefix with arms `gold` and `empty` before using it.
"""
import random
from datasets import load_dataset

REPOS = ["pytest-dev/pytest", "pylint-dev/pylint", "pallets/flask", "sympy/sympy", "sphinx-doc/sphinx",
         "astropy/astropy", "django/django", "mwaskom/seaborn"]
ds = load_dataset("princeton-nlp/SWE-bench_Verified", split="test", revision="c104f840cc67f8b6eec6f759ebc8b2693d585d4a")
rng, piles = random.Random(0), []
for repo in REPOS:
    ids = sorted(r["instance_id"] for r in ds if r["repo"] == repo)
    rng.shuffle(ids)
    piles.append(ids)
dealt = [pile[k] for k in range(max(map(len, piles))) for pile in piles if k < len(pile)]
open("samples.txt", "w").write("\n".join(dealt[:100]) + "\n")
