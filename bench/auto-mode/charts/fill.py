# /// script
# requires-python = ">=3.11"
# dependencies = ["matplotlib>=3.9", "numpy"]
# ///
"""Fill the auto mode post from results.json files: charts into the blog's public folder, tables and
captions into the {/* AUTO:name */} ... {/* /AUTO:name */} slots of the MDX.

uv run fill.py --public P.json [--champagne C.json] --post path/to/index.mdx --assets path/to/public/blog/slug
uv run fill.py --demo --post COPY.mdx --assets DIR   # illustrative, never on the real post
"""
import argparse, json, pathlib, re, subprocess, sys
import plots

SLUG_URL = "/blog/auto-mode-on-modelplane"


def pct(e):
    return "never reaches 80%" if e is None else f"{e['est']:.0%} ({e['lo']:.0%}–{e['hi']:.0%})"


def ms(lat):
    return "" if lat is None else f"{lat['p50']:.0f} / {lat['p95']:.0f}ms"


def table(res):
    rows = [r for r in res["routers"] if r["family"] != "reference"]
    rows.sort(key=lambda r: (r.get("cpt80") is None, (r.get("cpt80") or {}).get("est", 9)))
    out = ["| Router | Cost at 80% of the gap (95% interval) | Cost at 50% of the gap | Area under the curve | Decision time p50 / p95 |",
           "|---|---|---|---|---|"]
    for r in rows:
        c50, lat = r.get("cpt50"), r.get("latency_ms")
        out.append(f"| {r['label']} | {pct(r.get('cpt80'))} | {'' if c50 is None else format(c50['est'], '.0%')} | "
                   f"{'' if r.get('auc') is None else format(r['auc'], '.2f')} | "
                   f"{ms(lat)} |")
    return "\n".join(out)


def image(name, alt):
    return f"![{alt}]({SLUG_URL}/{name}.svg)"


def fill(text, name, body):
    pat = re.compile(r"(\{/\* AUTO:%s \*/\})(.*?)(\{/\* /AUTO:%s \*/\})" % (name, name), re.S)
    if not pat.search(text):
        sys.exit(f"slot {name} missing from the post")
    return pat.sub(lambda m: f"{m.group(1)}\n{body}\n{m.group(3)}", text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--public"); ap.add_argument("--champagne"); ap.add_argument("--demo", action="store_true")
    ap.add_argument("--post", required=True); ap.add_argument("--assets", required=True)
    a = ap.parse_args()
    pub = plots.demo() if a.demo else json.load(open(a.public))
    if pub["meta"].get("illustrative") and "auto-mode-on-modelplane/index.mdx" in a.post:
        sys.exit("refusing to put illustrative data in the real post")
    args = ["--demo"] if a.demo else ["--public", a.public] + (["--champagne", a.champagne] if a.champagne else [])
    subprocess.run([sys.executable, str(pathlib.Path(__file__).with_name("plots.py")), *args, "--out", a.assets], check=True)
    m = pub["meta"]
    t = pathlib.Path(a.post).read_text()
    t = fill(t, "benchmark", f"{m['n_test']:,} test items. Cheap model: {m['cheap']}. Strong model: {m['strong']}."
                             + (f" Pipeline `{m['pipeline_hash']}`." if m.get("pipeline_hash") else ""))
    t = fill(t, "chart-curves", image("cost-vs-quality", "Quality gap recovered against cost for each router, with random routing and the oracle for reference"))
    t = fill(t, "chart-cost80", image("cost-at-80", "Each router's cost to recover 80% of the quality gap, with 95% intervals"))
    t = fill(t, "table-public", table(pub))
    asking = pathlib.Path(a.assets, "ways-of-asking.svg").exists()
    t = fill(t, "chart-asking", image("ways-of-asking", "Cost to recover 80% of the gap for each way of asking the decision model") if asking else "")
    t = fill(t, "chart-sizes", image("router-size", "Cost to recover 80% of the gap against router model size"))
    if a.champagne:
        ch = json.load(open(a.champagne))
        t = fill(t, "chart-agent", image("agent-traffic", "Cost to recover 80% of the gap on our agent traffic, with 95% intervals"))
        t = fill(t, "table-agent", table(ch))
    pathlib.Path(a.post).write_text(t)
    print("filled", a.post)


if __name__ == "__main__":
    main()
