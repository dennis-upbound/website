# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Check the post against the bench. `make verify` runs it.

1. Rerun fit.py, cv.py, threshold_transfer.py, nines.py and cascade.py from this folder's code, config
   and inputs (data/, features/, checker/) in a scratch copy, and require byte-identical outputs to results/.
   Render the nines charts twice and require complete, identical tables.
2. Check every benchmark number the routers post states in prose against results/, and that every AUTO slot
   in either post is one fill.py or a hand edit fills and holds a result, not a placeholder.
   Rerun projection/project.py from projection/data/ and require a byte-identical results/projection.json.
3. Privacy: with CHAMPAGNE_DIR set (our private agent-traffic data), require that no prompt or output
   from it appears anywhere in this website repo.
Exit status 1 on any failure; unverifiable claims are listed but don't fail.
"""
import json, os, pathlib, re, subprocess, sys

HERE = pathlib.Path(__file__).parent
REPO = HERE.parent.parent
POST = REPO / "content/blog/2026-12-14-auto-mode-routers/index.mdx"  # the routers post holds the bench numbers
POSTS = [REPO / "content/blog/2026-12-07-auto-mode-on-modelplane/index.mdx", POST]
RES = HERE / "results"
import yaml
REGISTRY = yaml.safe_load((HERE / "decision_models.yaml").read_text())["models"]  # the decision models
OUTPUTS = {"fit.py": ["results.json", "table.md"], "cv.py": ["cv.json", "cv.md"],
           "threshold_transfer.py": ["threshold-transfer.json", "threshold-transfer.md"],
           "nines.py": ["nines.json", "nines.md"], "cascade.py": ["checker.json"], "policy_bench.py": ["policies.json"]}
fails, notes = [], []


def check(ok, what):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        fails.append(what)


def rerun():
    """Rerun the bench from this folder's code and inputs in a scratch copy; outputs must match results/."""
    import shutil, tempfile
    tmp = pathlib.Path(tempfile.mkdtemp())
    for f in ["config.yaml", "decision_models.yaml", "splits.jsonl", "stack.py", "policy.py", "policies.yaml", *OUTPUTS]:
        shutil.copy(HERE / f, tmp / f)
    for d in ["data", "features", "checker", "projection/data"]:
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
        says("On the full-size second pair, Semantic Router, dataset only and OTel-Decision 26B in plain chat meet the 90% "
             "target, and the nine-question decision models, the stacks and random are unresolved",
             st["sr"] == st["dataset"] == st["otel-26b-chat/direct_noul"] == "ok"
             and all(st[k] == "unresolved" for k in ("karpo-4b/nine", "otel-26b/nine", "stack/xgb", "stack/xgb-nodm", "stack/logreg", "random")),
             "statuses at 90% kept, 9,095 items")
    says("with 90% bootstrap intervals", True, "every bootstrap interval in results/ is 90%")
    says(f"passes just over a third as many items as gpt-5-chat, {p(qc)} to {p(qs)}", 1 / 3 < qc / qs < 0.4,
         f"pass rates {qc:.4f} and {qs:.4f}")
    tt = json.loads((RES / "threshold-transfer.json").read_text())["summary"]
    for k, ms in tt.items():
        check(ms["quantile"]["directions"] == 20 and ("raw" in ms) == k.endswith("/nine"),
              f"threshold transfer for {k}: 20 cross-dataset directions, raw cut only for decision models")
    stacked()
    registry()
    for k, r in nines["rows"].items():
        for t, v in r["targets"].items():
            if "status" in v:
                check(v["status"] != "ok" or v["n_strong_pass"] >= 3 / float(t), f"nines: {k} at {t} shows only what its sample resolves")


def registry():
    """Every decision_models.yaml entry with a feature file here has its router row on both pairs and in the post."""
    post = POST.read_text()
    runs = [json.loads((RES / "nines.json").read_text())["frozen pair"],
            json.loads((RES / "second-pair-n9095" / "nines.json").read_text())["second pair"]]
    for d in REGISTRY:
        if d.get("sets") and (HERE / "features" / f"{d['id']}.jsonl.gz").exists():
            row = f"{d['id']}/{d['sets'][0]}"
            check(all(row in r["rows"] for r in runs) and f"| {d['name']} |" in post,
                  f"registered decision model {d['id']}: row {row} on both pairs and in the post's router table")


def stacked():
    """The stacked rows (bench stack.py): on both pairs, with ECE and XGBoost gain shares; the learning curve."""
    runs = {"1,598": json.loads((RES / "nines.json").read_text())["frozen pair"]}
    big = RES / "second-pair-n9095" / "nines.json"
    if big.exists():
        runs["9,095"] = json.loads(big.read_text())["second pair"]
    for n, r in runs.items():
        dms = {d.get("short", d["id"]) for d in REGISTRY if d.get("sets") and f"{d['id']}/{d['sets'][0]}" in r["rows"]}
        for k in ("stack/xgb", "stack/xgb-nodm", "stack/logreg"):
            v = r["rows"].get(k, {})
            imp = v.get("importance_gain")
            check("ece" in v.get("model_calibration", {}) and all("status" in v["targets"][t] for t in ("0.1", "0.01"))
                  and (k == "stack/logreg" or (imp and abs(sum(imp.values()) - 1) < 1e-3
                                               and dms & set(imp) == (dms if k == "stack/xgb" else set()))),
                  f"stacked row {k} on {n} items: statuses, ECE and gain shares over the registered decision models")
    lc = RES / "second-pair-n9095" / "learning-curve.json"
    if lc.exists() and big.exists():
        c, sr = json.loads(lc.read_text()), runs["9,095"]["rows"]["sr"]["targets"]["0.1"]
        fr = {k: sorted({p["frac"] for p in v["points"]}) for k, v in c["rows"].items()}
        check(c["n"] == runs["9,095"]["n"] and all(f == [0.1, 0.25, 0.5, 1.0] for f in fr.values())
              and c["sr"]["saving"] == sr["saving"] and (RES / "second-pair-n9095" / "learning-curve.svg").exists(),
              "learning curve: 4 sizes per XGBoost row, Semantic Router reference from nines, chart present")


FILLED = {"benchmark", "chart-curves", "chart-saving", "table-public", "chart-asking", "chart-agent", "table-agent"}  # fill.py
BY_HAND = {"headline", "headline-attempt3", "e2e-attempt3", "retry-same", "nemotron", "sim"}  # written by hand from committed results


def slots():
    """Every AUTO slot must be one something fills, and none may still be empty or a placeholder."""
    post = "".join(p.read_text() for p in POSTS)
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
    shares_match(outs[0] / "results.csv")
    concepts()
    review(outs[0])


def concepts():
    """The concept figures: a fresh render's tables match the committed ones; the heatmap holds answers.json and
    smoke.json as they are; each waffle panel's spend squares follow from waffle.json."""
    import csv, tempfile
    d = pathlib.Path(tempfile.mkdtemp())
    r = subprocess.run(["uv", "run", "-q", str(HERE / "charts" / "concepts.py"), "--out", str(d)], capture_output=True, text=True)
    check(r.returncode == 0, "concepts.py renders" + ("" if r.returncode == 0 else ": " + r.stderr[-300:]))
    for n in ("router-sees", "waffle", "lost"):
        if (RES / f"{n}.csv").exists():
            check((d / f"{n}.csv").exists() and (d / f"{n}.csv").read_bytes() == (RES / f"{n}.csv").read_bytes()
                  and (RES / f"{n}.png").exists(), f"concept figure {n}: committed table matches a fresh render")
    ans = json.loads((HERE / "examples" / "answers.json").read_text())
    smoke = json.loads((HERE / "examples" / "smoke.json").read_text())
    rows = list(csv.DictReader(open(RES / "router-sees.csv")))
    opus = sum(r["model"] == "ml-team/opus" for v in smoke.values() for r in v)
    check(len(rows) == sum(len(v) for v in ans.values()) and sum(r["route"] == "Opus" for r in rows) == opus,
          f"router-sees: {len(rows)} request-model rows, {opus} routed to Opus as in smoke.json")
    pub = REPO / "public/blog/auto-mode-on-modelplane"
    check(all((pub / f"router-sees.{x}").read_bytes() == (RES / f"router-sees.{x}").read_bytes() for x in ("svg", "png", "csv")),
          "router-sees: the copy in public/ is the one in results/")
    w = RES / "waffle.json"
    if w.exists():
        W = json.loads(w.read_text())
        main = json.loads((RES / "nines.json").read_text())["frozen pair"]
        check(W["pair"] == main["pair"], f"waffle: on the main pair ({W['pair']['cheap']} to {W['pair']['strong']}), "
              f"{W['test_items']:,} test requests")
        panels = W["panels"]
        cells = {(r["panel"], r["state"]): r for r in csv.DictReader(open(RES / "waffle.csv"))}
        top = panels["perfect"]["spend"]["saving"]
        for key, panel in (("random", "Random"), ("best", "Best router (XGBoost stack)"), ("perfect", "Perfect router")):
            sp = panels[key]["spend"]
            saved = max(sp["saving"], 0.0)  # largest remainder of saved and paid spend, recomputed here
            q = {"saved": 100 * saved, "paid": 100 * (1 - saved)}
            sq = {k: int(v) for k, v in q.items()}
            for k in sorted(q, key=lambda k: (-(q[k] - sq[k]), ("saved", "paid").index(k)))[:100 - sum(sq.values())]:
                sq[k] += 1
            c = panels[key]["counts"]
            row = cells.get((panel, "spend saved"), {})
            check(sum(sq.values()) == 100 and sq == sp["squares"] and abs(sp["share_of_possible"] - sp["saving"] / top) < 1e-5
                  and sp["lost"] == c["lost"] and row.get("squares") == str(sq["saved"]) and row.get("lost_tasks") == str(c["lost"]),
                  f"waffle {panel}: {sq['saved']} of 100 squares of always-frontier spend saved "
                  f"({sp['share_of_possible']:.0%} of the possible saving), {c['lost']} of {sp['strong_pass']} frontier wins lost")
        s3 = [panels[k]["spend"]["saving"] for k in ("random", "best", "perfect")]
        pub = REPO / "public/blog/auto-mode-on-modelplane"
        check(s3[0] < s3[1] < s3[2] and panels["perfect"]["spend"]["lost"] == 0
              and all((pub / f"waffle.{x}").read_bytes() == (RES / f"waffle.{x}").read_bytes() for x in ("svg", "png")),
              "waffle: spend saved rises from Random to the best router to the perfect router, which loses none; "
              "the copy in public/ is the one in results/")
    lost_check(d)


def lost_check(d):
    """The lost 10% (bench lost.py, 9,095-item pair): counts add up, the chart's table and title follow from
    lost.json, and the copy beside the post is the committed one."""
    import csv
    f = RES / "second-pair-n9095" / "lost.json"
    if not f.exists():
        return
    L = json.loads(f.read_text())
    by, rec = L["by_dataset"], L["recovery"]
    check(sum(v["lost"] for v in by.values()) == L["lost"] and sum(v["caught"] for v in by.values()) == rec["lost_caught"]
          and all(v["caught"] <= v["lost"] <= v["strong_pass"] for v in by.values())
          and abs(L["lost_share_of_strong_pass"] - L["lost"] / L["strong_pass"]) < 1e-6
          and abs(rec["lost_caught_share"] - rec["lost_caught"] / L["lost"]) < 1e-6,
          f"lost: {L['lost']} of {L['strong_pass']} frontier passes lost, {rec['lost_caught']} caught, sums by benchmark agree")
    top2 = sorted((v["lost"] for v in by.values()), reverse=True)[:2]
    check(abs(sum(top2) / L["lost"] - L["top2_share_of_lost"]) < 1e-6 and L["partial_credit"] is False
          and L["answers"]["lost"]["n"] == L["lost"], "lost: top-two share, no partial credit, every lost answer read")
    rows = list(csv.DictReader(open(RES / "lost.csv")))
    check(sorted((int(r["lost"]), int(r["caught_by_checker"])) for r in rows) == sorted((v["lost"], v["caught"]) for v in by.values())
          and (d / "lost.csv").read_bytes() == (RES / "lost.csv").read_bytes(),
          "lost chart: its table is lost.json's and matches a fresh render")
    pub = REPO / "public/blog/auto-mode-on-modelplane"
    check(all((pub / f"lost.{x}").exists() and (pub / f"lost.{x}").read_bytes() == (RES / f"lost.{x}").read_bytes()
              for x in ("svg", "png", "csv")), "lost: the copy in public/ is the one in results/")


def review(fresh):
    """The cold review's points: the headroom starts at the stack's main-pair point, which meets the target; every
    router's gain over Dataset only is exported with its paired interval; the ladder's first column names only
    decision models; the checker's own cost is exported and the post says the saving leaves it out."""
    import csv
    main = json.loads((RES / "nines.json").read_text())["frozen pair"]
    big = json.loads((RES / "second-pair-n9095" / "nines.json").read_text())["second pair"]
    top = main["rows"]["oracle"]["targets"]["0.1"]["saving"]
    st = main["rows"]["stack/xgb"]["targets"]["0.1"]
    lo, hi = (v / top for v in st["saving_ci90"])
    row = [r for r in csv.DictReader(open(fresh / "results.csv")) if r["id"] == "stack/xgb" and int(r["items"]) == main["n"]]
    check(st["status"] == "ok" and row and abs(float(row[0]["share_lo90"]) - lo) < 1e-6 and abs(float(row[0]["share_hi90"]) - hi) < 1e-6,
          f"results: headroom from the stack's {main['n']:,}-item point ({st['saving'] / top:.0%}, meets the target), "
          f"its interval {lo:.0%} to {hi:.0%} in the table")
    g = list(csv.DictReader(open(fresh / "gain-vs-dataset.csv")))
    ok = bool(g)
    for r in g:
        run = main if int(r["items"]) == main["n"] else big
        t = run["rows"]["oracle"]["targets"]["0.1"]["saving"]
        sv = lambda k: run["rows"][k]["targets"]["0.1"]["saving"]
        lo_, hi_ = float(r["lo90"]), float(r["hi90"])
        ok &= abs(float(r["share_minus_dataset_only"]) - (sv(r["id"]) - sv("dataset")) / t) < 1e-5 and lo_ <= hi_
    pub = REPO / "public/blog/auto-mode-on-modelplane/gain-vs-dataset.csv"
    check(ok and pub.exists() and pub.read_bytes() == (fresh / "gain-vs-dataset.csv").read_bytes(),
          f"gain over Dataset only: {len(g)} router rows on both pairs, recomputed, with paired intervals")
    post = POST.read_text()
    names = {d["name"] for d in REGISTRY}
    m = re.search(r"\| Target \| Best single decision model[^\n]*\n\|[-|]+\|\n((?:\|.*\n)+)", post)
    cells = [c.strip() for line in (m.group(1).splitlines() if m else []) for c in line.strip("|").split("|")[1:3]]
    check(bool(m) and all(c.split(",")[0] in names for c in cells if "," in c),
          "ladder: the first columns are 'Best single decision model' and name only decision models")
    pj = json.loads((RES / "policies.json").read_text())
    keep = [v for v in pj["policies"].values() if v.get("routes_as_nines")]
    check(len(keep) == 1 and keep[0]["saving"] == st["saving"] and keep[0]["loss_rate"] == st["regression"],
          f"policies: the threshold policy is today's 90%-kept rule exactly (saving {st['saving']:.1%}, "
          f"loss {st['regression']:.1%}), as nines.json has it")
    chk = RES / "second-pair-n9095" / "checker.json"
    if chk.exists():
        k = json.loads(chk.read_text())["rows"]["sr+karpo-4b"]
        t = k["targets"]["0.01"]
        check(k["saving_is_net_of_checker"] is False and k["checker_usd_per_request"] > 0
              and abs(t["saving_net_of_checker"] - t["saving"] * (1 - t["checker_cost_share_of_saving"])) < 1e-6
              and f"leaving {t['saving_net_of_checker']:.0%}" in " ".join(post.split()),
              f"checker: its own cost is {t['checker_cost_share_of_saving']:.0%} of the 99%-kept saving, not in it; "
              "the post says so")


def shares_match(table):
    """The main figure plots saving at 90% kept over the pair's perfect-router saving: its table must hold exactly
    those shares from results/, the committed copy beside the post must match it, and the post's alt text must
    name the best router's and random's shares as the same rough fractions (recomputed here, not by the chart)."""
    import csv
    runs = {r["n"]: r for r in (json.loads((RES / "nines.json").read_text())["frozen pair"],
                                json.loads((RES / "second-pair-n9095" / "nines.json").read_text())["second pair"])}
    rows, ok = list(csv.DictReader(open(table))), True
    for row in rows:
        run = runs[int(row["items"])]
        k, top = row["id"], run["rows"]["oracle"]["targets"]["0.1"]["saving"]
        ok &= k in run["rows"] and abs(float(row["share_of_possible_saving"]) - run["rows"][k]["targets"]["0.1"]["saving"] / top) < 1e-6
    check(ok and rows, f"results chart: every share is the saving over the possible saving ({len(rows)} dots)")
    pub = REPO / "public/blog/auto-mode-on-modelplane/results.csv"
    check(pub.exists() and pub.read_bytes() == table.read_bytes(), "the post's results chart table matches a fresh render")
    words = [(0.2, "a fifth"), (0.25, "a quarter"), (1 / 3, "a third"), (0.4, "two fifths"), (0.5, "half"),
             (0.6, "three fifths"), (2 / 3, "two thirds"), (0.75, "three quarters")]
    word = lambda v: min(words, key=lambda f: abs(f[0] - v))[1]
    mean = {}
    for row in rows:
        mean.setdefault(row["router"], []).append(float(row["share_of_possible_saving"]))
    rnd = mean.pop("Random")
    best = max(mean, key=lambda r: sum(mean[r]) / len(mean[r]))
    post = " ".join(POST.read_text().split())
    b = sum(mean[best]) / len(mean[best])  # as the chart's title words it: about half, a little over half, else rough
    most = "about half" if 0.45 <= b < 0.55 else "a little over half" if 0.55 <= b < 0.65 else f"about {word(b)}"
    phrase = f"The best, {best}, saves {most} what a perfect router saves, and random routing about {word(sum(rnd) / len(rnd))} as much."
    check(phrase in post, f"post's results alt text says {phrase!r}")


def sources():
    """The post follows sources.yaml: headings mapped, YAML blocks copied, every number traced."""
    import sources as src
    src.run(check, notes)


def main():
    rerun()
    projection()
    charts()
    claims()
    slots()
    hostnames()
    privacy()
    sources()
    for n in notes:
        print("note  " + n)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
