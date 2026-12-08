# /// script
# requires-python = ">=3.11"
# dependencies = ["matplotlib>=3.9", "numpy", "pyyaml"]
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
from plots import fraction, most_of, shares
from plots import BAD, BG, GOOD, GRID, HEAD, INK, INK2, INK3, PCT, SMALL, TEXT, TITLE_FONT, W, bare, heading, name, plt

SR_INK = "#9DB4C8"                # Semantic Router: light grey-blue, neither good nor bad
# operating-point labels: (cost share, nines) in empty space; a thin leader runs to the dot when it isn't adjacent
LABEL_AT = {"karpo-4b/nine": (0.56, 1.45), "sr": (0.62, 0.45), "random": (0.90, 0.55)}
CHECKER_AT = (0.55, 10 ** -1.7)    # "router + checker" label, in data coordinates
FLOOR = 1e-3                      # three nines; anything better is drawn at the floor
SHOWN = plots.with_registry(["karpo-4b/nine", "otel-26b/nine", "sr", "bge", "features", "dataset"])  # the post's routers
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
                            ("Perfect router", rows["oracle"]["targets"]["0.1"], (10, -5), "left"),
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


ROWS = plots.with_registry(["karpo-4b/nine", "karpo-4b/probe", "karpo-4b/ft", "qwen3-0.6b/ft", "otel-26b/nine", "sr", "bge",
                            "features", "dataset", "random"])
PAIRS = [("o", "1,598 items", -0.17), ("D", "9,095 items", 0.17)]  # marker, key label, row offset


FIGURE = ["stack/xgb", "sr", "otel-26b/nine", "karpo-4b/nine", "qwen3-0.6b/ft", "dataset"]  # the main figure's rows;
# every other router (new registry entries too) is in the raw table


def mean_shares(runs):
    """Each figure row's share of the possible saving at 90% kept, averaged over the pairs it ran on."""
    return {k: float(np.mean([shares(r, k)[0] for r in runs if k in r["rows"]]))
            for k in FIGURE if any(k in r["rows"] for r in runs)}


def results(runs, out, name_):
    """The post's main figure: each router's saving at 90% kept as a share of what a perfect router saves on that
    pair, one dot per pair on a light 0-to-all track, 90% intervals scaled the same way; filled meets the target,
    hollow is unresolved. Random is a red band; the headroom past the best router is shaded once. Rows absent
    from a run are skipped, so trained rows and new decision models appear when nines.json has them."""
    mean = mean_shares(runs)
    keys = sorted(mean, key=lambda k: -mean[k])  # best first, so the headroom note sits above it
    best = keys[0]
    n = len(keys)
    H = 2.6 + 0.55 * n  # inches: 1.2 above the plot for the title, 1.4 below for the axis and key
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0.27, 1.4 / H, 0.68, (H - 2.6) / H])
    bare(ax)
    ax.set_xlim(0, 1.0); ax.set_xticks([0, .25, .5, .75, 1])
    ax.set_xticklabels(["0", "a quarter", "half", "three quarters", "all of it"], color=INK2, fontsize=SMALL)
    ax.set_xlabel("Share of the possible saving", fontsize=TEXT, color=INK2, labelpad=8)
    ax.set_ylim(n - 0.5, -1.1)
    rnd = [shares(r, "random")[0] for r in runs]
    lo_r, hi_r = min(rnd) - 0.01, max(rnd) + 0.01
    ax.axvspan(lo_r, hi_r, color=BAD, alpha=0.35, lw=0, zorder=0)
    ax.text((lo_r + hi_r) / 2, n - 0.47, "Random", color=INK2, fontsize=SMALL - 1, ha="center", va="bottom")
    for i, k in enumerate(keys):
        ax.plot([0, 1], [i, i], color="#0B2A3F", linewidth=9, solid_capstyle="butt", zorder=0)  # the possible saving
        for (m, lab, dy), run in zip(PAIRS, runs):
            if k not in run["rows"]:
                continue
            v, (lo, hi), t = shares(run, k)
            ok = t["status"] == "ok"
            c = GOOD if ok else INK2
            ax.plot([lo, hi], [i + dy, i + dy], color=INK3, linewidth=1.2, zorder=1)
            dot = ax.scatter([v], [i + dy], marker=m, s=55, zorder=3, linewidth=1.8, color=c if ok else BG, edgecolor=c)
            tip(dot, f"{name(k)}, {lab}: {pct(v)} of the possible saving ({pct(lo)} to {pct(hi)}), saving "
                     f"{pct(t['saving'])}, {'meets 90% kept' if ok else t['status']}")
    top = max(shares(r, best)[0] for r in runs if best in r["rows"])
    ax.fill_between([top, 1], -0.34, 0.34, color=INK3, alpha=0.18, lw=0, zorder=0)
    ax.annotate("", xy=(top, -0.5), xytext=(1, -0.5), arrowprops=dict(arrowstyle="|-|,widthA=0.3,widthB=0.3",
                color=INK2, lw=1))
    ax.text(1, -0.62, f"headroom: about {fraction(1 - top)} of the saving no router reaches yet",
            color=INK2, fontsize=SMALL - 1, ha="right", va="bottom")
    wrap = lambda t: t if len(t) <= 22 or ", " not in t else ",\n".join(t.rsplit(", ", 1))  # long names on two lines
    ax.set_yticks(range(n)); ax.set_yticklabels([wrap(name(k)) for k in keys], color=INK, fontsize=TEXT)
    from matplotlib.lines import Line2D
    keyh = [Line2D([], [], marker=m, color="none", markerfacecolor=INK2, markeredgecolor=INK2, markersize=7) for m, _, _ in PAIRS]
    keyh += [Line2D([], [], marker="o", color="none", markerfacecolor=GOOD, markeredgecolor=GOOD, markersize=7),
             Line2D([], [], marker="o", color="none", markerfacecolor=BG, markeredgecolor=INK2, markersize=7, markeredgewidth=1.5)]
    fig.legend(keyh, [lab for _, lab, _ in PAIRS] + ["meets 90% kept", "unresolved"], loc="lower left",
               bbox_to_anchor=(0.02, 0.01), ncol=4, frameon=False, labelcolor=INK2, fontsize=SMALL, handletextpad=0.3, columnspacing=1.0)
    heading(fig, f"The best routers get {most_of(mean[best])} the possible saving",
            "Keeping 90% of what the strong model solves.\n"
            "100% is a router that knows which requests the cheap model handles.", 1 - 0.2 / H)
    save(fig, out, name_)
    with open(out / f"{name_}.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "router", "pair", "items", "share_of_possible_saving", "share_lo90", "share_hi90", "saving",
                    "saving_lo90", "saving_hi90", "possible_saving", "regression", "status"])
        for run in runs:
            for k in keys + ["random"]:
                if k in run["rows"]:
                    v, (lo, hi), t = shares(run, k)
                    ci = t.get("saving_ci90") or [None, None]
                    w.writerow([k, name(k), f"{run['pair']['cheap']} to {run['pair']['strong']}", run["n"], v, lo, hi,
                                t["saving"], ci[0], ci[1], run["rows"]["oracle"]["targets"]["0.1"]["saving"],
                                t["regression"], t.get("status")])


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
