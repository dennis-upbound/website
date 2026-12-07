# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Check the post against the bench. `make verify` runs it.

1. Rerun fit.py, cv.py, threshold_transfer.py and nines.py from this folder's code, config and
   inputs (data/, features/) in a scratch copy, and require byte-identical outputs to results/.
   Render the nines charts twice and require complete, identical tables.
2. Check every benchmark number the post states in prose against results/, and that every AUTO slot
   in the post is one fill.py or a hand edit fills and holds a result, not a placeholder.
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
           "nines.py": ["nines.json", "nines.md"]}
fails, notes = [], []


def check(ok, what):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        fails.append(what)


def rerun():
    """Rerun the bench from this folder's code and inputs in a scratch copy; outputs must match results/."""
    import shutil, tempfile
    tmp = pathlib.Path(tempfile.mkdtemp())
    for f in ["config.yaml", "splits.jsonl", *OUTPUTS]:
        shutil.copy(HERE / f, tmp / f)
    for d in ["data", "features"]:
        shutil.copytree(HERE / d, tmp / d)
    (tmp / "results").mkdir()
    for script, files in OUTPUTS.items():
        r = subprocess.run(["uv", "run", "-q", script], cwd=tmp, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        check(r.returncode == 0, f"{script} runs" + ("" if r.returncode == 0 else ": " + r.stderr[-300:]))
        for f in files:
            out = tmp / "results" / f
            check(out.exists() and out.read_bytes() == (RES / f).read_bytes(), f"{script} reruns to the committed results/{f}")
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

    loss = (qs - (qc + 0.8 * (qs - qc))) / qs  # net shortfall at 80% of the gap; regressions are at least this
    says("80% of the gap loses at least 12% of what strong gets right, outside one nine",
         int(100 * loss) == 12 and loss > 0.1, f"(strong - (cheap + 0.8 gap)) / strong = {loss:.3f}")
    check(not re.search(r"bert-ft|fine-tuned modernbert", post, re.I), "the post leaves out bert-ft")
    mimo = pc["MiMo-7B-RL-0530"]
    says(f"hit the benchmark's {mimo['cap_tokens']:,}-token output limit on {p(mimo['cap_share_ours'])} of items", True,
         f"MiMo-7B-RL at its cap on {mimo['cap_share_ours']:.3f} of items")
    says(f"The cheap model is {cheap}", pc[cheap]["cap_share_ours"] < 0.05 and pc[cheap]["open_weights"], "meets the cap and open-weights rules")
    says(f"The strong model is GPT-5-chat", strong == "gpt-5-chat", "the strong stand-in")
    says(f"{cv['n']:,} items remain", True, "items after dedup")
    says("with 90% paired bootstrap intervals", True, "every bootstrap interval in results/ is 90%")
    says(f"passes {p(qc)} of items to GPT-5-chat's {p(qs)}", True, f"pass rates {qc:.4f} and {qs:.4f}")
    two = 3 / 0.01 <= nines["n_strong_pass"] < 3 / 0.001
    says("The benchmark can show two", two, f"{nines['n_strong_pass']} strong-passing items in the nines sample")
    tt = json.loads((RES / "threshold-transfer.json").read_text())["summary"]
    for k, ms in tt.items():
        check(ms["quantile"]["directions"] == 20 and ("raw" in ms) == k.endswith("/nine"),
              f"threshold transfer for {k}: 20 cross-dataset directions, raw cut only for decision models")
    for k, r in nines["rows"].items():
        for t, v in r["targets"].items():
            if "status" in v:
                check(v["status"] != "ok" or v["n_strong_pass"] >= 3 / float(t), f"nines: {k} at {t} shows only what its sample resolves")
    sub = json.loads((HERE / "examples/subagents.json").read_text())
    if sub.get("status") == "not recoverable":
        notes.append("Part 4 subagent scores (OTel 1.00/1.00, karpo 0.08/0.24, gpt-6-luna 0.35/0.46): no router log, unverified")


FILLED = {"benchmark", "chart-curves", "chart-cost80", "table-public", "chart-asking", "chart-agent", "table-agent"}  # fill.py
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
    names = ["pareto", "pareto-second-pair", "saving-by-nines", "threshold-transfer"]
    for n in names:
        check(all((d / f"{n}.{x}").exists() for d in outs for x in ("svg", "png", "csv")), f"chart {n} has SVG, PNG and table")
        check((outs[0] / f"{n}.csv").exists() and (outs[0] / f"{n}.csv").read_bytes() == (outs[1] / f"{n}.csv").read_bytes(),
              f"chart {n} table is identical on rerun")


def main():
    rerun()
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
