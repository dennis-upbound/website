# /// script
# requires-python = ">=3.11"
# dependencies = ["matplotlib>=3.9", "numpy"]
# ///
"""Fill the auto mode post from the bench's outputs: charts into the blog's public folder, tables and
captions into the {/* AUTO:name */} ... {/* /AUTO:name */} slots of the MDX.

uv run fill.py --bench ../results --post path/to/index.mdx --assets path/to/public/blog/slug
uv run fill.py --public P.json [--champagne C.json] --post ... --assets ...   # a SCHEMA.md file directly
uv run fill.py --demo --post COPY.mdx --assets DIR   # illustrative, never on the real post

--bench reads cv.json (nested cross-validation, the ranking) and results.json (the test split, secondary)
and writes public.json in SCHEMA.md's shape next to them.
"""
import argparse, json, pathlib, re, subprocess, sys
import plots

SLUG_URL = "/blog/auto-mode-on-modelplane"


def pct(e):
    return "never reaches 80%" if e is None else f"{e['est']:.0%} ({e['lo']:.0%} to {e['hi']:.0%})"


def signed(e):
    return "" if e is None else f"{e['est']:+.0%} ({e['lo']:+.0%} to {e['hi']:+.0%})"


def est(v, flip=False):
    """{est, ci90: [lo, hi]} from the bench -> {est, lo, hi}; flip turns a saving into a cost share."""
    if v is None or v.get("est") is None:
        return None
    lo, hi = v["ci90"]
    return {"est": 1 - v["est"], "lo": 1 - hi, "hi": 1 - lo} if flip else {"est": v["est"], "lo": lo, "hi": hi}


NOT_IN_POST = {"bert-ft"}  # kept in the results files, left out of the post


def adapt(cv, test, run="frozen pair"):
    """SCHEMA.md's public.json from cv.json and results.json. Intervals are 90%; for the preregistered rows
    the CPT(80%) interval and the paired differences come from the refit bootstrap."""
    r = cv[run]
    test_rows = {t["router"]: t for t in test["routers"]}
    routers = []
    for k, v in sorted(r["rows"].items()):
        if k.split("/")[0].split(" ")[0] in NOT_IN_POST:
            continue
        f = v.get("refit", {})
        cpt80 = est(v["cpt80_saving"], flip=True)
        if f:
            lo, hi = f["cpt80_saving_ci90"]
            cpt80 = {"est": cpt80["est"], "lo": 1 - hi, "hi": 1 - lo}
        diff = lambda ref: (None if f"minus_{ref}_ci90" not in f else
                            {"est": v.get(f"cpt80_minus_{ref}", v.get("minus_random", {})).get("est"),
                             "lo": f[f"minus_{ref}_ci90"][0], "hi": f[f"minus_{ref}_ci90"][1],
                             "holm_p": f.get(f"minus_{ref}_holm_p")})
        t = test_rows.get(k)
        routers.append({"id": k, "label": v["label"], "family": v["family"], "headline": bool(f) and k != "dataset",
                        "cpt80": cpt80, "vs_sr": diff("sr"), "vs_random": diff("random"),
                        "at_threshold": {"saving": est(v["saving_at_threshold"]), "gap": est(v["gap_at_threshold"])},
                        "roc_auc": v["gain_roc_auc"], "cost_curve_area": v["cost_curve_area"],
                        "test_cpt80": est(t["pooled"]["cpt80_saving_vs_strong"], flip=True) if t else None,
                        "latency_ms": None, "curve": v["curve"]})
    for k, v in r["reference"].items():
        routers.append({"id": k, "label": v["label"], "family": "reference", "headline": True,
                        "cpt80": est(v["cpt80_saving"], flip=True), "cost_curve_area": v["cost_curve_area"], "curve": v["curve"]})
    forms = {"nine": "nine questions", "narrow_score": "nine questions as scores", "direct_choice": "direct question, choice",
             "direct_noul": "direct question, yes/no", "direct_score": "direct question, score"}
    asking = [{"id": t["router"], "family": "decision", "model": t["router"].split("/")[0],
               "label": f"{t['router'].split('/')[0]}, {forms[t['router'].split('/')[1]]}",
               "cpt80": est(t["pooled"]["cpt80_saving_vs_strong"], flip=True)}
              for t in test["routers"] if "/" in t["router"] and t["router"].split("/")[0] not in NOT_IN_POST and "(" not in t["router"] and t["router"].split("/")[1] in forms]
    return {"slice": "public", "routers": routers, "asking": asking,
            "meta": {"cheap": r["pair"]["cheap"], "strong": r["pair"]["strong"], "n": r["n"], "n_test": test["n"]["test"],
                     "interval": 0.9, "exploratory": True, "random_cpt80": est(r["random_cpt80_saving"], flip=True),
                     "method": "nested 5-fold cross-validation over all items; test split secondary", "illustrative": False}}


def ms(lat):
    return "" if lat is None else f"{lat['p50']:.0f} / {lat['p95']:.0f}ms"


def table(res):
    rows = [r for r in res["routers"] if r["family"] != "reference"]
    rows.sort(key=lambda r: (r.get("cpt80") is None, (r.get("cpt80") or {}).get("est", 9)))
    f2 = lambda v, fmt=".2f": "" if v is None else format(v, fmt)
    out = ["| Router | CPT(80%): cost share of always-strong (90% interval) | vs Semantic Router (paired) | vs random (paired) "
           "| Saving at the validation threshold | Gap recovered there | ROC AUC | Cost-curve area | Test split CPT(80%) | Decision time p50 / p95 |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        at = r.get("at_threshold") or {}
        out.append(f"| {r['label']} | {pct(r.get('cpt80'))} | {signed(r.get('vs_sr'))} | {signed(r.get('vs_random'))} | "
                   f"{'' if at.get('saving') is None else pct(at['saving'])} | {'' if at.get('gap') is None else pct(at['gap'])} | "
                   f"{f2(r.get('roc_auc'))} | {f2(r.get('cost_curve_area'))} | "
                   f"{'' if r.get('test_cpt80') is None else format(r['test_cpt80']['est'], '.0%')} | {ms(r.get('latency_ms'))} |")
    return "\n".join(out)


STATUS = {"ok": "meets target", "unresolved": "unresolved", "not reached": "not reached", "not resolvable": "can't resolve"}
SHOWN = ["karpo-4b/nine", "otel-26b/nine", "sr", "bge", "features", "dataset"]  # the post's routers


def ci(v, lohi, d=0):
    return f"{v:.{d}%}" if not lohi else f"{v:.{d}%} ({lohi[0]:.{d}%} to {lohi[1]:.{d}%})"


def nines_table(pub):
    """The post's results table at one nine; ROC AUC, net quality and the dataset one-hot variants folded away."""
    run, cv = pub["nines"]["frozen pair"], {r["id"]: r for r in pub["routers"]}
    rows = run["rows"]
    keys = sorted((k for k in SHOWN if k in rows), key=lambda k: -rows[k]["targets"]["0.1"]["saving"])
    out = ["| Router | Saving at 90% kept (90% interval) | Regression rate (upper end of 90% interval) | Status |",
           "|---|---|---|---|"]
    for k in keys + ["random", "oracle"]:
        s = rows[k]["targets"]["0.1"]
        reg = f"{s['regression']:.1%}" + (f" ({s['regression_ci90'][1]:.1%})" if s.get("regression_ci90") else "")
        out.append(f"| {plots.name(k)} | {ci(s['saving'], s.get('saving_ci90'))} | {reg} | {STATUS.get(s.get('status'), 'reference')} |")
    out += ["", "<details>", "<summary>More numbers</summary>", "",
            "| Router | Net quality vs strong (90% interval) | ROC AUC | Saving at 90% kept with the dataset added |",
            "|---|---|---|---|"]
    for k in keys + ["random"]:
        s, c, plus = rows[k]["targets"]["0.1"], cv.get(k, {}), rows.get(k + " +dataset")
        out.append(f"| {plots.name(k)} | {ci(s['net'], s.get('net_ci90'))} | "
                   f"{'' if c.get('roc_auc') is None else format(c['roc_auc'], '.2f')} | "
                   f"{'' if not plus else ci(plus['targets']['0.1']['saving'], plus['targets']['0.1'].get('saving_ci90'))} |")
    out += ["", "</details>"]
    return "\n".join(out)


def asking(pub):
    """One sentence on the ways of asking, checked against the test split: every form's 90% interval overlaps the
    direct question's for both decision models."""
    by = {}
    for r in pub["asking"]:
        by.setdefault(r["model"], {})[r["label"].split(", ", 1)[1]] = r["cpt80"]
    for model, forms in by.items():
        direct = [v for f, v in forms.items() if f.startswith("direct")]
        for f, v in forms.items():
            assert any(v["lo"] <= d["hi"] and d["lo"] <= v["hi"] for d in direct), f"{model} {f} separates from the direct question"
    return ("No way of asking clearly beats the direct question. On the test split, every form's 90% interval "
            "overlaps a direct question's, for karpo 4B and for OTel-Decision 26B.")


def ladder(pub):
    """Nines ladder: best router, Semantic Router, random and the oracle at one, two and three nines; then the same
    for the second pair at full size when results/second-pair-n9095/ exists."""
    out = ladder_table(pub["nines"]["frozen pair"]["rows"], cascade_note=True)
    big = (pub.get("nines_scaled") or {}).get("second pair")
    if big:
        out += (f"\n\nOn the second pair, {big['pair']['cheap']} to {big['pair']['strong']}, every item both models answered "
                f"gives {big['n']:,} items, {big['n_strong_pass']:,} of which {big['pair']['strong']} passes. That is enough "
                f"to resolve 99.9% kept:\n\n" + ladder_table(big["rows"]))
    return out


def ladder_table(rows, cascade_note=False):
    cell = lambda s: (f"{s['saving']:.0%}" + ("" if s.get("status") in (None, "ok") else f", {STATUS[s['status']]}")
                      if s.get("status") not in ("not reached", "not resolvable") else STATUS[s["status"]])
    casc = "cascade" in rows
    out = ["| Target | Best point estimate | Semantic Router | Random | Oracle |" + (" Cascade, perfect verifier |" if casc else ""),
           "|---|---|---|---|---|" + ("---|" if casc else "")]
    for t, name in (("0.1", "90% kept"), ("0.01", "99% kept"), ("0.001", "99.9% kept")):
        best = max((k for k in SHOWN if k in rows), key=lambda k: rows[k]["targets"][t]["saving"])
        b = rows[best]["targets"][t]
        bc = cell(b) if b.get("status") in ("not reached", "not resolvable") else f"{plots.name(best)}, {cell(b)}"
        out.append(f"| {name} | {bc} | {cell(rows['sr']['targets'][t])} | {cell(rows['random']['targets'][t])} | "
                   f"{cell(rows['oracle']['targets'][t])} |" + (f" {cell(rows['cascade']['targets'][t])} |" if casc else ""))
    if casc and cascade_note:  # what nines.py's cascade() computes
        assert len({round(rows["cascade"]["targets"][t]["saving"], 6) for t in rows["cascade"]["targets"]}) == 1
        out += ["", "The cascade column is not a router we ran. It tries the cheap model on every request, a perfect verifier "
                "(the benchmark's stored outcome) checks the answer, and a failed check sends the request to the strong model, "
                "paying for both calls. It never regresses, so its saving is the same at every target. No real verifier is "
                "perfect, so it bounds what verification could buy."]
    return "\n".join(out)


def benchmark(pub):
    m, nn = pub["meta"], pub["nines"]
    f, s2 = nn["frozen pair"], (pub.get("nines_scaled") or nn)["second pair"]  # the full-size second pair when there is one
    keep = [s2["rows"][k]["targets"]["0.1"]["saving"] for k in SHOWN if k in s2["rows"]]
    return (f"The benchmark has {m['n']:,} items. The quality targets use the {f['n']:,} outside {', '.join(f['excluded'])}, "
            f"whose labels are partial credit. The cheap model is {m['cheap']} and the strong model is {m['strong']}. "
            f"On a second pair, {s2['pair']['cheap']} to {s2['pair']['strong']} ({s2['n']:,} items without {', '.join(s2['excluded'])} and MMLU-Pro), random already saves "
            f"{s2['rows']['random']['targets']['0.1']['saving']:.0%} at 90% kept and the routers save {min(keep):.0%} to {max(keep):.0%}.")


def image(name, alt):
    return f"![{alt}]({SLUG_URL}/{name}.svg)"


def fill(text, name, body):
    pat = re.compile(r"(\{/\* AUTO:%s \*/\})(.*?)(\{/\* /AUTO:%s \*/\})" % (name, name), re.S)
    if not pat.search(text):
        sys.exit(f"slot {name} missing from the post")
    return pat.sub(lambda m: f"{m.group(1)}\n{body}\n{m.group(3)}", text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench"); ap.add_argument("--public"); ap.add_argument("--champagne"); ap.add_argument("--demo", action="store_true")
    ap.add_argument("--post", required=True); ap.add_argument("--assets", required=True)
    a = ap.parse_args()
    if a.bench:
        b = pathlib.Path(a.bench)
        a.public = str(b / "public.json")
        pub = adapt(json.loads((b / "cv.json").read_text()), json.loads((b / "results.json").read_text()))
        if (b / "nines.json").exists():
            pub["nines"] = json.loads((b / "nines.json").read_text())
        if (b / "second-pair-n9095" / "nines.json").exists():  # the second pair at full size (scale.py)
            pub["nines_scaled"] = json.loads((b / "second-pair-n9095" / "nines.json").read_text())
        pathlib.Path(a.public).write_text(json.dumps(pub, indent=1, sort_keys=True) + "\n")
    pub = plots.demo() if a.demo else json.load(open(a.public))
    if pub["meta"].get("illustrative") and "auto-mode-on-modelplane/index.mdx" in a.post:
        sys.exit("refusing to put illustrative data in the real post")
    args = ["--demo"] if a.demo else ["--public", a.public] + (["--champagne", a.champagne] if a.champagne else [])
    subprocess.run([sys.executable, str(pathlib.Path(__file__).with_name("plots.py")), *args, "--out", a.assets], check=True)
    if pub.get("nines"):  # the Pareto and saving-by-nines charts
        subprocess.run([sys.executable, str(pathlib.Path(__file__).with_name("nines_charts.py")), "--bench", a.bench, "--out", a.assets], check=True)
    m = pub["meta"]
    t = pathlib.Path(a.post).read_text()
    if pub.get("nines"):
        t = fill(t, "benchmark", benchmark(pub))
        t = fill(t, "chart-curves", image("pareto", "Share of the strong model's passes kept, on a log scale, against cost for karpo 4B and Semantic Router with 90% bootstrap bands, and Random, each with its operating point and saving at 90% kept, plus Always cheap, Always strong and Oracle"))
        t = fill(t, "chart-saving", image("saving-by-nines", "Saving at 90% kept for each router and Random with 90% intervals, filled where the router meets the target, against the Oracle") + "\n\n" + ladder(pub))
        t = fill(t, "table-public", nines_table(pub))
    else:
        t = fill(t, "benchmark", f"{m.get('n', m['n_test']):,} items. Cheap model: {m['cheap']}. Strong model: {m['strong']}.")
        t = fill(t, "chart-curves", image("cost-vs-quality", "Quality gap recovered against cost for each router, with random routing and the oracle for reference"))
        t = fill(t, "chart-saving", image("cost-at-80", "Each router's cost to recover 80% of the quality gap, with 90% intervals"))
        t = fill(t, "table-public", table(pub))
    if pub.get("asking"):
        t = fill(t, "chart-asking", asking(pub))
    if a.champagne:
        ch = json.load(open(a.champagne))
        t = fill(t, "chart-agent", image("agent-traffic", "Cost to recover 80% of the gap on our agent traffic, with 90% intervals"))
        t = fill(t, "table-agent", table(ch))
    pathlib.Path(a.post).write_text(t)
    print("filled", a.post)


if __name__ == "__main__":
    main()
