# /// script
# requires-python = ">=3.11"
# dependencies = ["matplotlib>=3.9", "numpy", "pyyaml"]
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
    out = ["| Router | CPT(80%): cost share of always-frontier (90% interval) | vs Semantic Router (paired) | vs random (paired) "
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
SHOWN = plots.with_registry(["karpo-4b/nine", "otel-26b/nine", "sr", "bge", "features", "dataset",
         "karpo-4b/probe", "karpo-4b/ft", "qwen3-0.6b/ft",
         "stack/xgb", "stack/xgb-nodm", "stack/logreg"])  # the post's routers; trained and stacked rows when present


def ci(v, lohi, d=0):
    return f"{v:.{d}%}" if not lohi else f"{v:.{d}%} ({lohi[0]:.{d}%} to {lohi[1]:.{d}%})"


def nines_table(pub):
    """What the main figure doesn't show, folded away: regression rate, net quality, ROC AUC and the dataset one-hot
    variants, on the 1,598-item set."""
    run, cv = pub["nines"]["frozen pair"], {r["id"]: r for r in pub["routers"]}
    rows = run["rows"]
    keys = sorted((k for k in SHOWN if k in rows), key=lambda k: -rows[k]["targets"]["0.1"]["saving"])
    out = ["<details>", f"<summary>More numbers, {run['n']:,} items</summary>", "",
           "| Router | Regression rate (upper end of 90% interval) | Net quality vs frontier (90% interval) | ROC AUC | Saving at 90% kept with the dataset added |",
           "|---|---|---|---|---|"]
    for k in keys + ["random"]:
        s, c, plus = rows[k]["targets"]["0.1"], cv.get(k, {}), rows.get(k + " +dataset")
        out.append(f"| {plots.name(k)} | {s['regression']:.1%} ({s['regression_ci90'][1]:.1%}) | {ci(s['net'], s.get('net_ci90'))} | "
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
    return ("Narrow questions are no cheaper than asking for the decision directly. On the test split, the cost to recover "
            "80% of the quality gap has a 90% interval that overlaps a direct question's for every way of asking, for "
            "karpo 4B and for OTel-Decision 26B.")


def ladder(pub):
    """One small table: per target, the best single decision model, Random and the Oracle on each pair; then the
    cascade bound. Only decision model rows compete for the first column, so it names the same kind of router
    everywhere."""
    runs = [pub["nines"]["frozen pair"]] + ([pub["nines_scaled"]["second pair"]] if pub.get("nines_scaled") else [])
    cell = lambda s: (STATUS[s["status"]] if s.get("status") in ("not reached", "not resolvable") else
                      f"{s['saving']:.0%}" + ("" if s.get("status") in (None, "ok") else f", {STATUS[s['status']]}"))
    head = ["Target"] + [f"{c}, {r['n']:,} items" for c in ("Best single decision model", "Random", "Oracle") for r in runs]
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for t, label in (("0.1", "90% kept"), ("0.01", "99% kept"), ("0.001", "99.9% kept")):
        best = []
        for r in runs:
            k = max((k for k in plots.DM_ROWS if k in r["rows"]),  # stacks: stacked()
                    key=lambda k: r["rows"][k]["targets"][t]["saving"])
            b = r["rows"][k]["targets"][t]
            best.append(cell(b) if b.get("status") in ("not reached", "not resolvable") else f"{plots.name(k)}, {cell(b)}")
        out.append("| " + " | ".join([label] + best + [cell(r["rows"][k]["targets"][t]) for k in ("random", "oracle") for r in runs]) + " |")
    if all("cascade" in r["rows"] for r in runs) and not pub.get("checker_scaled"):
        sv = [r["rows"]["cascade"]["targets"]["0.1"]["saving"] for r in runs]
        assert all(len({round(v["saving"], 6) for v in r["rows"]["cascade"]["targets"].values()}) == 1 for r in runs)
        out += ["", f"A cascade that tries the cheap model on every request, checks the answer with a perfect verifier and "
                f"escalates on a failed check saves {' and '.join(f'{v:.0%}' for v in sv)} at every target, because it never "
                f"regresses. We did not run it. It bounds what verification could buy."]
    return "\n".join(out)


def stacked(pub):
    """One sentence: the XGBoost stack against Semantic Router alone and against itself without the decision models,
    at 90% kept on both pairs. Holds only while the stack's interval overlaps Semantic Router's on both."""
    runs = [pub["nines"]["frozen pair"], pub["nines_scaled"]["second pair"]]
    s = lambda k: [r["rows"][k]["targets"]["0.1"] for r in runs]
    xgb, sr, nodm = s("stack/xgb"), s("sr"), s("stack/xgb-nodm")
    assert all(a["saving_ci90"][0] <= b["saving_ci90"][1] and b["saving_ci90"][0] <= a["saving_ci90"][1] for a, b in zip(xgb, sr))
    p = lambda v: " and ".join(f"{x['saving']:.0%}" for x in v)
    return (f"An XGBoost model stacked on these signals saves {p(xgb)} at 90% kept on the {runs[0]['n']:,} and "
            f"{runs[1]['n']:,} items, against {p(sr)} for Semantic Router alone and {p(nodm)} without the decision "
            f"models, and its intervals overlap Semantic Router's.")


def checker_table(pub):
    """Router plus checker on the full-size pair: Semantic Router alone, with each checker, and the cascade that tries
    cheap first with a perfect checker; then the checkers' calibration and misses."""
    ch, nn = pub.get("checker_scaled"), pub.get("nines_scaled")
    if not ch or not ch.get("rows"):
        return ""
    sr = nn["second pair"]["rows"]["sr"]["targets"]
    cell = lambda s: (STATUS[s["status"]] if s.get("status") in ("not reached", "not resolvable") else
                      f"{s['saving']:.0%}" + ("" if s.get("status") in (None, "ok") else f", {STATUS[s['status']]}"))
    rows = sorted(ch["rows"].items())
    who = lambda r: r["label"].split(" + ")[1].replace(" checker", "")
    head = ["Target", "Semantic Router alone"] + [f"+ {who(r)} checker" for _, r in rows] + ["Cheap first, perfect checker"]
    kc = ch["rows"]["sr+karpo-4b"]["targets"]
    assert kc["0.01"]["saving"] > 2 * sr["0.01"]["saving"], "the checker sentence says karpo more than doubles the saving"
    assert round(kc["0.1"]["saving"], 6) == round(sr["0.1"]["saving"], 6), "the checker sentence says it adds nothing at 90%"
    assert all(r["targets"]["0.001"]["status"] == "not reached" for _, r in rows), "the checker sentence says no router reaches 99.9%"
    out = [f"At 99% kept, a karpo 4B checker more than doubles Semantic Router's saving, to {kc['0.01']['saving']:.0%} from "
           f"{sr['0.01']['saving']:.0%}. At 90% kept the saving doesn't change, and no router reaches 99.9%.", "",
           f"On the full-size pair ({ch['n']:,} items), the checker reads each answer that Semantic Router leaves on the "
           "cheap model and sends the request to the frontier model when it doubts the answer. The last column tries the cheap "
           "model on every request and escalates exactly its failures, so it never regresses and saves the same at every "
           "target.", "",
           "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for t, label in (("0.1", "90% kept"), ("0.01", "99% kept"), ("0.001", "99.9% kept")):
        out.append("| " + " | ".join([label, cell(sr[t])] + [cell(r["targets"][t]) for _, r in rows]
                                     + [f"{ch['cascade']['saving']:.0%}"]) + " |")
    ece = " and ".join(f"{r['checker_ece']:.2f} for {who(r)}" for _, r in rows)
    miss = " and ".join(f"{r['checker_miss_rate_99']:.0%} ({who(r)})" for _, r in rows)
    assert all(r["checker_ece"] > 0.1 for _, r in rows), "the calibration sentence says the checkers are not calibrated"
    out += ["", f"Both checkers are poorly calibrated, with expected calibration error {ece}. At the 99%-kept threshold the "
                f"checkers still accept {miss} of the cheap model's failures they see."]
    k99 = kc["0.01"]
    if k99.get("checker_cost_share_of_saving") is not None:  # cascade.py: the saving counts model calls only
        out[-1] += (f" The karpo 4B checker's own GPU time is not in these savings: it adds about "
                    f"{k99['checker_cost_share_of_saving']:.0%} of the 99%-kept saving, leaving "
                    f"{k99['saving_net_of_checker']:.0%}.")
    return "\n".join(out)


def benchmark(pub):
    m, nn = pub["meta"], pub["nines"]
    f, s2 = nn["frozen pair"], (pub.get("nines_scaled") or nn)["second pair"]  # the full-size second pair when there is one
    return "\n".join([
        "| Pair | Cheap model | Frontier model | Items | Frontier model passes |", "|---|---|---|---|---|",
        f"| Main | {m['cheap']} | {m['strong']} | {f['n']:,} | {f['n_strong_pass']:,} |",
        f"| Second, full-size | {s2['pair']['cheap']} | {s2['pair']['strong']} | {s2['n']:,} | {s2['n_strong_pass']:,} |",
        "", f"The quality targets leave out {', '.join(f['excluded'])}, whose labels are partial credit, which takes the main "
            f"pair from {m['n']:,} items to {f['n']:,}."])


def results_alt(pub):
    """The main figure's alt text, with the same shares the chart draws (nines_charts.mean_shares)."""
    import nines_charts
    runs = [pub["nines"]["frozen pair"], pub["nines_scaled"]["second pair"]]
    mean = nines_charts.mean_shares(runs)
    best = max(mean, key=mean.get)
    rnd = sum(plots.shares(r, "random")[0] for r in runs) / len(runs)
    return (f"Each router's saving at 90% kept, as a share of the most any router could save, on both benchmark pairs "
            f"(1,598 and 9,095 requests), with 90% intervals. The best, {plots.name(best)}, gets "
            f"{plots.most_of(mean[best])} of it, and random routing about {plots.fraction(rnd)}. Filled dots meet the "
            f"target and hollow dots are unresolved.")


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
        for key, f in (("checker", b / "checker.json"), ("checker_scaled", b / "second-pair-n9095" / "checker.json")):
            if f.exists():  # router + checker (bench checker/cascade.py)
                pub[key] = json.loads(f.read_text())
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
        t = fill(t, "chart-curves", image("results", results_alt(pub))
                 + "\n\n<details>\n<summary>Cost against quality curves</summary>\n\n"
                 + image("pareto", "Share of the frontier model's passes kept, on a log scale, against cost for karpo 4B and Semantic Router with 90% bootstrap bands, and Random. Dots mark each line's point at 90% kept. Diamonds mark the reference points.")
                 + "\n\n</details>")
        t = fill(t, "chart-saving", ladder(pub) + ("\n\n" + stacked(pub) if "stack/xgb" in pub["nines"]["frozen pair"]["rows"] else "")
                 + ("\n\n" + checker_table(pub) if pub.get("checker_scaled") else ""))
        t = fill(t, "table-public", nines_table(pub))
    else:
        t = fill(t, "benchmark", f"{m.get('n', m['n_test']):,} items. Cheap model: {m['cheap']}. Frontier model: {m['strong']}.")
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
