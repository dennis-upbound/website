# /// script
# requires-python = ">=3.11"
# dependencies = ["matplotlib>=3.9", "numpy"]
# ///
"""Quality-target charts for the auto mode post, from the bench's results/nines.json.

uv run nines_charts.py --bench ../results --out DIR

Writes, each as SVG (hover tooltips through <title>) and PNG at 2x of the blog's 720 px width, with a
CSV table view beside it:
  pareto           cost share of always-strong against regression rate in nines (one panel): the
                   frontier, karpo and Semantic Router with 90% refit-bootstrap bands, random, the
                   other routers in grey, and always cheap, always strong and the oracle.
  saving-by-nines  saving at one nine per router with 90% intervals, random and the oracle as
                   reference lines, and what two and three nines show.
Color carries meaning only: green meets the target or is the frontier, red misses it, grey is
reference. Every status color is paired with a marker shape and a text label (red and green fail the
colorblind check alone).
"""
import argparse, csv, json, pathlib
import numpy as np
import plots  # the site's surfaces, inks and fonts
from plots import BAD, BG, GOOD, HEAD, INK, INK2, INK3, PCT, SMALL, TEXT, TITLE_FONT, W, bare, heading, name, plt

SR_INK = "#9DB4C8"                # Semantic Router: light grey-blue, neither good nor bad
# operating-point labels: (cost share, nines) in empty space; a thin leader runs to the dot when it isn't adjacent
LABEL_AT = {"karpo-4b/nine": (0.56, 1.45), "sr": (0.62, 0.45), "random": (0.90, 0.55)}
CHECKER_AT = (0.55, 10 ** -1.7)    # "router + checker" label, in data coordinates
FLOOR = 1e-3                      # three nines; anything better is drawn at the floor
SHOWN = ["karpo-4b/nine", "otel-26b/nine", "sr", "bge", "features", "dataset"]  # the post's routers
TIPS = {}


def tip(artist, text):
    gid = f"tip{len(TIPS)}"
    artist.set_gid(gid)
    TIPS[gid] = text


def save(fig, out, name):
    for ext in ("svg", "png"):
        fig.savefig(out / f"{name}.{ext}", dpi=200, metadata={"Date": None} if ext == "svg" else None)
    plt.close(fig)
    svg = out / f"{name}.svg"
    s = svg.read_text()
    for gid, text in TIPS.items():  # a <title> inside each tagged group is the hover tooltip
        s = s.replace(f'<g id="{gid}">', f'<g id="{gid}"><title>{text}</title>', 1)
    svg.write_text(s)
    TIPS.clear()


def pct(v):
    return f"{v:.0%}"


def short_model(m):
    return m.replace("-Instruct", "")


def pareto(run, out, name_, checker=None):
    """One message: karpo and Semantic Router against random, with each one's operating point at one nine; plus,
    when the bench has it, the router + checker curve (results/checker.json), dashed."""
    grid = np.array(run["grid"])
    rows = run["rows"]
    clip = lambda a: np.clip(np.array(a, float), FLOOR, 1)
    fig = plt.figure(figsize=(W, 6.2))
    ax = fig.add_axes([0.17, 0.12, 0.79, 0.68])
    bare(ax)
    ax.set_yscale("log"); ax.set_ylim(1, FLOOR * 0.75)  # inverted: fewer regressions is up
    ax.set_yticks([1, 0.1, 0.01, 0.001]); ax.set_yticklabels(["0%", "90%", "99%", "99.9%"])
    ax.set_ylabel("Share of strong's passes kept (log scale)", fontsize=TEXT, color=INK2, labelpad=8)
    ax.yaxis.set_minor_locator(plt.matplotlib.ticker.NullLocator())
    ax.set_xlim(0, 1.0); ax.set_xticks([0, .25, .5, .75, 1]); ax.xaxis.set_major_formatter(PCT)
    ax.set_xlabel(f"Cost, share of always using {run['pair']['strong']}", fontsize=TEXT, color=INK2, labelpad=8)
    for y, lab in ((0.1, "90% kept"), (0.01, "99% kept")):
        ax.axhline(y, color=INK3, linewidth=1, zorder=0)  # labelled at the left, where no curve runs that high
        ax.text(0.01, y, lab, fontsize=SMALL, color=INK3, va="bottom", ha="left", transform=ax.get_yaxis_transform())
    lines = [("random", BAD, (0, (4, 3)), False), ("sr", SR_INK, "-", True), ("karpo-4b/nine", GOOD, "-", True)]
    for k, c, ls, band in lines:
        r = rows[k]
        if band:
            lo, hi = (clip(b) for b in r["grid_band"][0])
            ax.fill_between(grid, lo, hi, color=c, alpha=0.12, linewidth=0, step="post", zorder=1)
        ln, = ax.step(grid, clip(r["grid"][0]), where="post", color=c, linewidth=2, linestyle=ls, zorder=3)
        tip(ln, f"{name(k)}: regression rate at each cost, 90% bootstrap band")
        s = r["targets"]["0.1"]  # the operating point the saving chart and the table use
        x, y = 1 - s["saving"], max(s["regression"], FLOOR)
        dot = ax.scatter([x], [y], s=60, color=c, edgecolor=BG, linewidth=1.5, zorder=5)
        tip(dot, f"{name(k)} at 90% kept: saving {pct(s['saving'])}, regression {s['regression']:.1%}")
        short = {"karpo-4b/nine": "karpo"}.get(k, name(k))
        lx, ln_ = LABEL_AT[k]
        ax.annotate(f"{short} {pct(s['saving'])}", (x, y), xytext=(lx, 10 ** -ln_), textcoords="data",
                    fontsize=SMALL, color=INK, ha="center", va="center", zorder=6,
                    arrowprops=dict(arrowstyle="-", color=INK3, linewidth=0.8, shrinkA=4, shrinkB=4))
    if checker and checker.get("rows"):
        k, r = max(checker["rows"].items(), key=lambda kv: -np.nansum(np.array(kv[1]["grid"][0], float)))  # the lower curve
        ln, = ax.step(grid, clip(r["grid"][0]), where="post", color=SR_INK, linewidth=2, linestyle=(0, (2, 2)), zorder=3)
        tip(ln, f"{r['label']}: regression rate at each cost (escalating the answers the checker trusts least)")
        g = np.array(r["grid"][0], float)
        i = int(np.flatnonzero(np.nan_to_num(g, nan=1) <= 0.05)[0])  # where it first keeps 95%
        ax.annotate("router + checker", (grid[i], max(g[i], FLOOR)), xytext=CHECKER_AT, textcoords="data", fontsize=SMALL,
                    color=INK, ha="center", va="center", zorder=6,
                    arrowprops=dict(arrowstyle="-", color=INK3, linewidth=0.8, shrinkA=4, shrinkB=4))
    for lab, a, off, ha in (("Always cheap", run["always_cheap"], (8, -10), "left"),
                            ("Oracle", rows["oracle"]["targets"]["0.1"], (10, -5), "left"),
                            ("Always strong", run["always_strong"], (-10, -14), "right")):
        x, y = 1 - a["saving"], max(a["regression"], FLOOR)
        sc = ax.scatter([x], [y], s=40, marker="D", color=INK3, edgecolor=BG, linewidth=1.2, zorder=5, clip_on=False)
        tip(sc, f"{lab}: cost {x:.0%}, regression {a['regression']:.1%}")
        ax.annotate(lab, (x, y), xytext=off, textcoords="offset points", fontsize=SMALL, color=INK2, ha=ha,
                    va="top" if off[1] < 0 else "bottom")
    keep = [rows[k]["targets"]["0.1"]["saving"] for k in SHOWN if k in rows and k != "dataset"]
    rnd = rows["random"]["targets"]["0.1"]["saving"]
    two = all(rows[k]["targets"]["0.01"]["status"] == "not reached" for k in SHOWN if k in rows)
    named = [rows[k]["targets"]["0.1"]["saving"] for k in ("karpo-4b/nine", "otel-26b/nine", "sr")]
    title = ("Decision models and Semantic Router save over 2x random at 90% kept." if min(named) > 2 * rnd else
             f"Decision models and Semantic Router save {pct(min(named))} to {pct(max(named))} at 90% kept, random {pct(rnd)}.")
    heading(fig, title.rstrip("."),
            ("No router keeps 99%. " if two else "") + "Up and to the left is better.\n"
            f"Stand-in pair: {short_model(run['pair']['cheap'])} to {run['pair']['strong']}, {run['n']:,} items.", 0.97)
    save(fig, out, name_)
    with open(out / f"{name_}.csv", "w", newline="") as fh:  # the table view
        w = csv.writer(fh)
        w.writerow(["router", "cost_share", "regression", "regression_lo90", "regression_hi90"])
        for k, *_ in lines:
            r = rows[k]
            band = r.get("grid_band", [[[None] * len(grid)] * 2])[0]
            for i, c in enumerate(grid):
                w.writerow([name(k), c, r["grid"][0][i], band[0][i], band[1][i]])


ROWS = ["karpo-4b/nine", "karpo-4b/probe", "karpo-4b/ft", "qwen3-0.6b/ft", "otel-26b/nine", "sr", "bge", "features", "dataset", "random"]
PAIRS = [("o", "1,598 items", -0.17), ("D", "9,095 items", 0.17)]  # marker, key label, row offset


def results(runs, out, name_):
    """The post's main figure: saving at 90% kept per router, one dot per pair, 90% intervals; filled meets the
    target, hollow is unresolved, Random red, the Oracle a grey line per pair. Rows absent from a run are skipped,
    so the probe and fine-tuned rows appear when nines.json has them."""
    keys = [k for k in ROWS if any(k in r["rows"] for r in runs)]
    n = len(keys)
    H = 2.6 + 0.55 * n  # inches: 1.2 above the plot for the title, 1.4 below for the axis and key
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0.27, 1.4 / H, 0.68, (H - 2.6) / H])
    bare(ax)
    ax.set_xlim(0, 0.8); ax.set_xticks([0, .2, .4, .6, .8]); ax.xaxis.set_major_formatter(PCT)
    ax.set_xlabel("Saving vs always using the strong model, at 90% kept", fontsize=TEXT, color=INK2, labelpad=8)
    ax.set_ylim(n - 0.5, -0.6)
    for j, ((m, lab, _), run, dash) in enumerate(zip(PAIRS, runs, ((0, (4, 3)), (0, (1, 2))))):
        o = run["rows"]["oracle"]["targets"]["0.1"]["saving"]
        ax.axvline(o, color=INK3, linewidth=1.2, linestyle=dash, zorder=0)
        ax.text(o + (0.008 if j else -0.008), -0.55, f"Oracle {pct(o)}", fontsize=SMALL - 1, color=INK3,
                ha="left" if j else "right", va="bottom")
    for i, k in enumerate(keys):
        for (m, lab, dy), run in zip(PAIRS, runs):
            if k not in run["rows"]:
                continue
            t = run["rows"][k]["targets"]["0.1"]
            lo, hi = t["saving_ci90"]
            ok = t["status"] == "ok"
            c = BAD if k == "random" else GOOD if ok else INK2
            ax.plot([lo, hi], [i + dy, i + dy], color=c if k == "random" else INK3, linewidth=1.4, zorder=1)
            dot = ax.scatter([t["saving"]], [i + dy], marker=m, s=55, zorder=3, linewidth=1.8,
                             color=c if (ok or k == "random") else BG, edgecolor=c)
            tip(dot, f"{name(k)}, {lab}: saving {pct(t['saving'])} ({pct(lo)} to {pct(hi)}), "
                     f"{'meets 90% kept' if ok else t['status']}")
            ax.text(hi + 0.012, i + dy, pct(t["saving"]), fontsize=SMALL - 1, color=INK2, va="center")
    ax.set_yticks(range(n)); ax.set_yticklabels([name(k).replace(", trained on", ",\ntrained on") for k in keys], color=INK, fontsize=TEXT)
    from matplotlib.lines import Line2D
    keyh = [Line2D([], [], marker=m, color="none", markerfacecolor=INK2, markeredgecolor=INK2, markersize=7) for m, _, _ in PAIRS]
    keyh += [Line2D([], [], marker="o", color="none", markerfacecolor=GOOD, markeredgecolor=GOOD, markersize=7),
             Line2D([], [], marker="o", color="none", markerfacecolor=BG, markeredgecolor=INK2, markersize=7, markeredgewidth=1.5)]
    fig.legend(keyh, [lab for _, lab, _ in PAIRS] + ["meets 90% kept", "unresolved"], loc="lower left",
               bbox_to_anchor=(0.02, 0.01), ncol=4, frameon=False, labelcolor=INK2, fontsize=SMALL, handletextpad=0.3, columnspacing=1.0)
    beats = []  # does an off-the-shelf decision model's interval clear Semantic Router's on either pair?
    for run in runs:
        sr = run["rows"]["sr"]["targets"]["0.1"]["saving_ci90"]
        beats += [run["rows"][k]["targets"]["0.1"]["saving_ci90"][0] > sr[1] for k in ("karpo-4b/nine", "otel-26b/nine")]
    trained = [k for k in plots.TRAINED if any(k in run["rows"] for run in runs)]
    tbeats = [run["rows"][k]["targets"]["0.1"]["saving_ci90"][0] > run["rows"]["sr"]["targets"]["0.1"]["saving_ci90"][1]
              for run in runs for k in trained if k in run["rows"]]
    title = ("Neither off-the-shelf nor trained decision models beat Semantic Router" if trained and not any(beats + tbeats)
             else "Off the shelf, decision models don't beat Semantic Router" if not any(beats)
             else "Off the shelf, a decision model beats Semantic Router")
    heading(fig, title, "Saving at 90% kept, with 90% intervals, on both benchmark pairs.\n"
            "Grey lines: the Oracle, the ceiling. It knows which items the cheap model passes.", 1 - 0.2 / H)
    save(fig, out, name_)
    with open(out / f"{name_}.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["router", "pair", "items", "saving", "saving_lo90", "saving_hi90", "regression", "status"])
        for run in runs:
            for k in keys + ["oracle"]:
                if k in run["rows"]:
                    t = run["rows"][k]["targets"]["0.1"]
                    ci = t.get("saving_ci90") or [None, None]
                    w.writerow([name(k), f"{run['pair']['cheap']} to {run['pair']['strong']}", run["n"], t["saving"],
                                ci[0], ci[1], t["regression"], t.get("status") or "reference"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    b, out = pathlib.Path(a.bench), pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    run = json.loads((b / "nines.json").read_text())["frozen pair"]
    big = b / "second-pair-n9095" / "nines.json"
    chk = b / "checker.json"
    pareto(run, out, "pareto", json.loads(chk.read_text()) if chk.exists() else None)
    results([run] + ([json.loads(big.read_text())["second pair"]] if big.exists() else []), out, "results")
    print("wrote pareto, results")


if __name__ == "__main__":
    main()
