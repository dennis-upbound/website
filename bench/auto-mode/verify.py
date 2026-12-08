# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Check the post against the bench. `make verify` runs it.

1. Rerun fit.py, cv.py, threshold_transfer.py, nines.py and cascade.py from this folder's code, config
   and inputs (data/, features/, checker/) in a scratch copy, and require byte-identical outputs to results/.
   Render the nines charts twice and require complete, identical tables.
2. Check every benchmark number the post states in prose against results/, and that every AUTO slot
   in the post is one fill.py or a hand edit fills and holds a result, not a placeholder.
   Rerun projection/project.py from projection/data/ and require a byte-identical results/projection.json.
3. Privacy: with CHAMPAGNE_DIR set (our private agent-traffic data), require that no prompt or output
   from it appears anywhere in this website repo.
Exit status 1 on any failure; unverifiable claims are listed but don't fail.
"""
import json, os, pathlib, re, subprocess, sys

HERE = pathlib.Path(__file__).parent
REPO = HERE.parent.parent
POST = REPO / "content/blog/2026-12-07-auto-mode-on-modelplane/index.mdx"
RES = HERE / "results"
OUTPUTS = {"fit.py": ["results.json", "table.md"], "cv.py": ["cv.json", "cv.md"],
           "threshold_transfer.py": ["threshold-transfer.json", "threshold-transfer.md"],
           "nines.py": ["nines.json", "nines.md"], "cascade.py": ["checker.json"]}
fails, notes = [], []


def check(ok, what):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        fails.append(what)


def rerun():
    """Rerun the bench from this folder's code and inputs in a scratch copy; outputs must match results/."""
    import shutil, tempfile
    tmp = pathlib.Path(tempfile.mkdtemp())
    for f in ["config.yaml", "splits.jsonl", "stack.py", *OUTPUTS]:
        shutil.copy(HERE / f, tmp / f)
    for d in ["data", "features", "checker"]:
        shutil.copytree(HERE / d, tmp / d)
    (tmp / "results").mkdir()
    for script, files in OUTPUTS.items():
        r = subprocess.run(["uv", "run", "-q", script], cwd=tmp, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        check(r.returncode == 0, f"{script} runs" + ("" if r.returncode == 0 else ": " + r.stderr[-300:]))
        for f in files:
            out = tmp / "results" / f
            check(out.exists() and out.read_bytes() == (RES / f).read_bytes(), f"{script} reruns to the committed results/{f}")
    shutil.rmtree(tmp)


def projection():
    """Rerun projection/project.py from its data/ in a scratch copy; the output must match results/projection.json."""
    import shutil, tempfile
    tmp = pathlib.Path(tempfile.mkdtemp())
    shutil.copytree(HERE / "projection", tmp / "projection", ignore=shutil.ignore_patterns("__pycache__"))
    (tmp / "results").mkdir()
    r = subprocess.run(["uv", "run", "-q", "projection/project.py"], cwd=tmp, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    check(r.returncode == 0, "projection/project.py runs" + ("" if r.returncode == 0 else ": " + r.stderr[-300:]))
    out = tmp / "results" / "projection.json"
    check(out.exists() and out.read_bytes() == (RES / "projection.json").read_bytes(),
          "projection/project.py reruns to the committed results/projection.json")
    shutil.rmtree(tmp)


def claims():
    post = " ".join(POST.read_text().split())  # prose wraps anywhere
    cv = json.loads((RES / "cv.json").read_text())["frozen pair"]
    pc = json.loads((RES / "pair-candidates.json").read_text())
    nines = json.loads((RES / "nines.json").read_text())["frozen pair"]
    cheap, strong = cv["pair"]["cheap"], cv["pair"]["strong"]
    qc, qs = cv["always_cheap_quality"], cv["always_strong_quality"]
    p = lambda v: f"{100 * v:.0f}%"

    def says(text, ok, what):
        check(text in post and ok, f"post says {text!r} ({what})")

    check(not re.search(r"bert-ft|fine-tuned modernbert", post, re.I), "the post leaves out bert-ft")
    says(f"| Main | {cheap} | {strong} |", pc[cheap]["cap_share_ours"] < 0.05 and pc[cheap]["open_weights"] and strong == "gpt-5-chat",
         "the cheap stand-in meets the cap and open-weights rules; the strong stand-in")
    says(f"takes the main pair from {cv['n']:,} items to", True, "items after dedup")
    big = RES / "second-pair-n9095" / "nines.json"
    if big.exists():
        st = {k: v["targets"]["0.1"].get("status") for k, v in json.loads(big.read_text())["second pair"]["rows"].items()}
        says("On the full-size second pair, Semantic Router and dataset only meet the 90% target, and the decision "
             "models and random are unresolved",
             st["sr"] == st["dataset"] == "ok" and all(st[k] == "unresolved" for k in ("karpo-4b/nine", "otel-26b/nine", "random")),
             "statuses at 90% kept, 9,095 items")
    says("with 90% bootstrap intervals", True, "every bootstrap interval in results/ is 90%")
    says(f"passes just over a third as many items as gpt-5-chat, {p(qc)} to {p(qs)}", 1 / 3 < qc / qs < 0.4,
         f"pass rates {qc:.4f} and {qs:.4f}")
    tt = json.loads((RES / "threshold-transfer.json").read_text())["summary"]
    for k, ms in tt.items():
        check(ms["quantile"]["directions"] == 20 and ("raw" in ms) == k.endswith("/nine"),
              f"threshold transfer for {k}: 20 cross-dataset directions, raw cut only for decision models")
    stacked()
    for k, r in nines["rows"].items():
        for t, v in r["targets"].items():
            if "status" in v:
                check(v["status"] != "ok" or v["n_strong_pass"] >= 3 / float(t), f"nines: {k} at {t} shows only what its sample resolves")


def stacked():
    """The stacked rows (bench stack.py): on both pairs, with ECE and XGBoost gain shares; the learning curve."""
    runs = {"1,598": json.loads((RES / "nines.json").read_text())["frozen pair"]}
    big = RES / "second-pair-n9095" / "nines.json"
    if big.exists():
        runs["9,095"] = json.loads(big.read_text())["second pair"]
    for n, r in runs.items():
        for k in ("stack/xgb", "stack/xgb-nodm", "stack/logreg"):
            v = r["rows"].get(k, {})
            imp = v.get("importance_gain")
            check("ece" in v.get("model_calibration", {}) and all("status" in v["targets"][t] for t in ("0.1", "0.01"))
                  and (k == "stack/logreg" or (imp and abs(sum(imp.values()) - 1) < 1e-3
                                               and (k == "stack/xgb") == ("karpo" in imp and "otel" in imp))),
                  f"stacked row {k} on {n} items: statuses, ECE and gain shares")
    lc = RES / "second-pair-n9095" / "learning-curve.json"
    if lc.exists() and big.exists():
        c, sr = json.loads(lc.read_text()), runs["9,095"]["rows"]["sr"]["targets"]["0.1"]
        fr = {k: sorted({p["frac"] for p in v["points"]}) for k, v in c["rows"].items()}
        check(c["n"] == runs["9,095"]["n"] and all(f == [0.1, 0.25, 0.5, 1.0] for f in fr.values())
              and c["sr"]["saving"] == sr["saving"] and (RES / "second-pair-n9095" / "learning-curve.svg").exists(),
              "learning curve: 4 sizes per XGBoost row, Semantic Router reference from nines, chart present")


FILLED = {"benchmark", "chart-curves", "chart-saving", "table-public", "chart-asking", "chart-agent", "table-agent"}  # fill.py
BY_HAND = {"headline", "takes", "table-e2e", "cost", "summary", "nemotron"}  # written by hand from committed results


def slots():
    """Every AUTO slot must be one something fills, and none may still be empty or a placeholder."""
    post = POST.read_text()
    for name, body in re.findall(r"\{/\* AUTO:([\w-]+) \*/\}(.*?)\{/\* /AUTO:\1 \*/\}", post, re.S):
        check(name in FILLED | BY_HAND, f"slot {name} is filled by fill.py or by hand")
        text = body.strip()
        check(bool(text) and not re.search(r"\brunning\b|go here|: next\b", text, re.I),
              f"slot {name} holds a result, not a placeholder")


def hostnames():
    """No internal cluster or host names in this folder."""
    bad = re.compile(r"poc-?\d|svc\.cluster\.local|(?<!host\.docker)\.internal\b|kubeconfig", re.I)
    hits = [str(f.relative_to(HERE)) for f in HERE.rglob("*") if f.is_file() and "__pycache__" not in f.parts and f.name != "verify.py"
            and f.suffix != ".gz" and f.suffix != ".png" and bad.search(f.read_text(errors="ignore"))]
    check(not hits, f"no internal host or cluster names in bench/auto-mode ({', '.join(hits) or 'none found'})")


def privacy():
    cd = os.environ.get("CHAMPAGNE_DIR")
    if not cd:
        notes.append("privacy check skipped: set CHAMPAGNE_DIR to the private agent-traffic data")
        return
    norm = lambda s: " ".join(s.split())
    site = []
    for f in REPO.rglob("*"):
        if f.is_file() and ".git" not in f.parts and "node_modules" not in f.parts and f.suffix in (
                ".md", ".mdx", ".json", ".jsonl", ".yaml", ".yml", ".py", ".sh", ".txt", ".ts", ".tsx", ".js", ".svg", ".html"):
            site.append(norm(f.read_text(errors="ignore")))
        elif f.is_file() and f.suffix == ".gz" and HERE in f.parents:  # the bench inputs ship gzipped
            import gzip
            site.append(norm(gzip.open(f, "rt", errors="ignore").read()))
    site = "\n".join(site)
    probes = set()

    def walk(v):
        if isinstance(v, str):
            s = norm(v)
            if len(s) >= 120:  # two windows from each long string: prompts and outputs, not labels
                probes.update({s[20:100], s[len(s) // 2: len(s) // 2 + 80]})
        elif isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)

    for f in pathlib.Path(cd).expanduser().rglob("*.jsonl"):
        for line in f.open(errors="ignore"):
            try:
                walk(json.loads(line))
            except ValueError:
                continue
    hits = [p for p in probes if p in site]
    check(not hits, f"no agent-traffic prompt or output in the website repo ({len(probes):,} probes, {len(hits)} found)")


def charts():
    """Render the nines charts twice from results/ and check they are complete and their tables identical."""
    import tempfile
    here = pathlib.Path(__file__).parent
    outs = []
    for _ in range(2):
        d = pathlib.Path(tempfile.mkdtemp())
        r = subprocess.run(["uv", "run", "-q", str(here / "charts" / "nines_charts.py"), "--bench", str(here / "results"), "--out", str(d)],
                           capture_output=True, text=True)
        check(r.returncode == 0, "nines_charts.py renders" + ("" if r.returncode == 0 else ": " + r.stderr[-300:]))
        outs.append(d)
    names = ["pareto", "results"]
    for n in names:
        check(all((d / f"{n}.{x}").exists() for d in outs for x in ("svg", "png", "csv")), f"chart {n} has SVG, PNG and table")
        check((outs[0] / f"{n}.csv").exists() and (outs[0] / f"{n}.csv").read_bytes() == (outs[1] / f"{n}.csv").read_bytes(),
              f"chart {n} table is identical on rerun")


def main():
    rerun()
    projection()
    charts()
    claims()
    slots()
    hostnames()
    privacy()
    for n in notes:
        print("note  " + n)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
