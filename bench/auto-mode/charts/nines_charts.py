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


def pareto(run, out, name_):
    """One message: karpo and Semantic Router against random, with each one's operating point at one nine."""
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


def saving_by_nines(run, out, name_):
    rows = run["rows"]
    keys = sorted((k for k in SHOWN if k in rows), key=lambda k: -rows[k]["targets"]["0.1"]["saving"]) + ["random"]
    n = len(keys)
    fig = plt.figure(figsize=(W, 5.0))
    ax = fig.add_axes([0.27, 0.2, 0.68, 0.6])
    bare(ax)
    ax.set_xlim(0, 0.7); ax.set_xticks([0, .2, .4, .6]); ax.xaxis.set_major_formatter(PCT)
    ax.set_xlabel(f"Saving vs always using {run['pair']['strong']}, at 90% kept", fontsize=TEXT, color=INK2, labelpad=8)
    ax.set_ylim(n - 0.4, -1.0)
    s = rows["oracle"]["targets"]["0.1"]["saving"]
    ax.axvline(s, color=INK3, linewidth=1.2, linestyle=(0, (4, 3)), zorder=0)
    ax.text(s, -0.8, f"Oracle {pct(s)}", fontsize=SMALL, color=INK3, ha="center", va="center",
            bbox=dict(boxstyle="square,pad=0.2", facecolor=BG, edgecolor="none"))
    for i, k in enumerate(keys):
        t = rows[k]["targets"]["0.1"]
        lo, hi = t["saving_ci90"]
        ok = t["status"] == "ok"
        c = BAD if k == "random" else GOOD if ok else INK2
        ax.plot([lo, hi], [i, i], color=c if k == "random" else INK3, linewidth=1.5, solid_capstyle="round", zorder=1)
        dot = ax.scatter([t["saving"]], [i], s=70, zorder=3, linewidth=2, color=c if (ok or k == "random") else BG, edgecolor=c)
        tip(dot, f"{name(k)}: saving {pct(t['saving'])} ({pct(lo)} to {pct(hi)}), "
                 f"regression {t['regression']:.1%}, {'meets 90%' if ok else t['status']}")
        ax.text(hi + 0.015, i, pct(t["saving"]), fontsize=SMALL, color=INK2, va="center")
    ax.set_yticks(range(n)); ax.set_yticklabels([name(k) for k in keys], color=INK, fontsize=TEXT)
    y0 = 0.07
    fig.text(0.27, y0, "●", color=GOOD, fontsize=TEXT, va="center")
    fig.text(0.30, y0, "meets 90% kept", color=INK2, fontsize=SMALL, va="center")
    fig.text(0.52, y0, "○", color=INK2, fontsize=TEXT + 2, va="center")
    fig.text(0.55, y0, "unresolved: interval crosses 90% kept", color=INK2, fontsize=SMALL, va="center")
    dm = max(rows[k]["targets"]["0.1"]["saving_ci90"][0] for k in ("karpo-4b/nine", "otel-26b/nine"))
    overlap = dm <= rows["sr"]["targets"]["0.1"]["saving_ci90"][1]
    best = keys[0] in ("karpo-4b/nine", "otel-26b/nine")
    heading(fig, ("Decision models save most at 90% kept" if best else f"{name(keys[0])} saves most at 90% kept")
            + (", but overlap Semantic Router" if overlap else ""),
            "Threshold: cheapest whose 95% Clopper-Pearson bound keeps 90%. Bars: 90% intervals.", 0.97)
    save(fig, out, name_)
    with open(out / f"{name_}.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["router", "target_regression", "saving", "saving_lo90", "saving_hi90", "regression", "status"])
        for k in keys + ["oracle", "cascade"]:
            if k in rows:
                for t, v in rows[k]["targets"].items():
                    ci = v.get("saving_ci90") or [None, None]
                    w.writerow([name(k), t, v["saving"], ci[0], ci[1], v["regression"], v.get("status") or "reference"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    b, out = pathlib.Path(a.bench), pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    run = json.loads((b / "nines.json").read_text())["frozen pair"]
    pareto(run, out, "pareto")
    saving_by_nines(run, out, "saving-by-nines")
    print("wrote pareto, saving-by-nines")


if __name__ == "__main__":
    main()
