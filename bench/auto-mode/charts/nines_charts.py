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
from plots import BAD, BG, GOOD, HEAD, INK, INK2, INK3, PCT, SMALL, TEXT, TITLE_FONT, W, bare, heading, plt

DIM = "#3E5A70"                   # other routers: present, not read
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


def pareto(run, out, name):
    grid = np.array(run["grid"])
    rows = run["rows"]
    clip = lambda a: np.clip(np.array(a, float), FLOOR, 1)
    fig = plt.figure(figsize=(W, 6.4))
    ax = fig.add_axes([0.17, 0.12, 0.79, 0.70])
    bare(ax)
    ax.set_yscale("log"); ax.set_ylim(1, FLOOR * 0.75)  # inverted: fewer regressions is up
    ax.set_yticks([1, 0.1, 0.01, 0.001]); ax.set_yticklabels(["0 nines", "1 nine", "2 nines", "3 nines"])
    ax.yaxis.set_minor_locator(plt.matplotlib.ticker.NullLocator())
    ax.set_xlim(0, 1.02); ax.set_xticks([0, .25, .5, .75, 1]); ax.xaxis.set_major_formatter(PCT)
    ax.set_xlabel(f"Cost, share of always using {run['pair']['strong']}", fontsize=TEXT, color=INK2, labelpad=8)
    ax.set_ylabel("Regression rate, in nines", fontsize=TEXT, color=INK2, labelpad=8)
    ax.axhline(0.1, color=INK3, linewidth=1, zorder=0)
    ax.text(0.01, 0.1, "one nine", fontsize=SMALL, color=INK3, va="bottom", ha="left",
            transform=ax.get_yaxis_transform())
    for k in SHOWN:  # every router in grey first
        if k in rows and k not in ("karpo-4b/nine", "sr"):
            ln, = ax.step(grid, clip(rows[k]["grid"][0]), where="post", color=DIM, linewidth=1.2, zorder=1)
            tip(ln, rows[k]["label"])
    rnd, = ax.step(grid, clip(rows["random"]["grid"][0]), where="post", color=INK3, linewidth=1.5,
                   linestyle=(0, (4, 3)), zorder=2)
    tip(rnd, "Random routing")
    styles = {"karpo-4b/nine": ("-", INK), "sr": ((0, (6, 2, 1.5, 2)), INK2)}
    for k, (ls, c) in styles.items():
        r = rows[k]
        lo, hi = (clip(b) for b in r["grid_band"][0])
        ax.fill_between(grid, lo, hi, color=c, alpha=0.10, linewidth=0, step="post", zorder=1)
        ln, = ax.step(grid, clip(r["grid"][0]), where="post", color=c, linewidth=2, linestyle=ls, zorder=3)
        tip(ln, f"{r['label']}: regression at each cost, 90% refit-bootstrap band")
    f, = ax.step(grid, clip(run["frontier"]["regression"]), where="post", color=GOOD, linewidth=2.5, zorder=4, alpha=0.9)
    tip(f, "Frontier: the cheapest router at each regression rate")

    from matplotlib.lines import Line2D
    ax.legend([Line2D([], [], color=GOOD, linewidth=2.5), Line2D([], [], color=INK, linewidth=2),
               Line2D([], [], color=INK2, linewidth=2, linestyle=(0, (6, 2, 1.5, 2))),
               Line2D([], [], color=INK3, linewidth=1.5, linestyle=(0, (4, 3)))],
              ["frontier", rows["karpo-4b/nine"]["label"], rows["sr"]["label"], "random"],
              loc="upper left", bbox_to_anchor=(0.0, 0.90), frameon=False, labelcolor=INK2, fontsize=SMALL, handlelength=2.4)
    pts = [("Always cheap", run["always_cheap"], (8, -10), "left"),
           ("Oracle", rows["oracle"]["targets"]["0.1"], (10, -5), "left"),
           ("Always strong", run["always_strong"], (-10, -14), "right")]
    for lab, a, off, ha in pts:
        x, y = 1 - a["saving"], max(a["regression"], FLOOR)
        sc = ax.scatter([x], [y], s=60, marker="D", color=INK2, edgecolor=BG, linewidth=1.5, zorder=5, clip_on=False)
        tip(sc, f"{lab}: cost {x:.0%}, regression {a['regression']:.1%}")
        ax.annotate(lab, (x, y), xytext=off, textcoords="offset points", fontsize=SMALL, color=INK2, ha=ha,
                    va="top" if off[1] < 0 else "bottom")
    keep = [rows[k]["targets"]["0.1"]["saving"] for k in SHOWN if k in rows and k != "dataset"]
    heading(fig, f"At one nine, routers save {pct(min(keep))} to {pct(max(keep))}; random saves "
                 f"{pct(rows['random']['targets']['0.1']['saving'])}",
            f"{run['pair']['cheap']} to {run['pair']['strong']}, {run['n']:,} items without "
            f"{', '.join(run['excluded'])}.\nShaded: 90% bootstrap bands. Grey: other routers. Up is better.", 0.97)
    save(fig, out, name)
    with open(out / f"{name}.csv", "w", newline="") as fh:  # the table view
        w = csv.writer(fh)
        w.writerow(["router", "cost_share", "regression", "regression_lo90", "regression_hi90"])
        for k in SHOWN + ["random"]:
            if k in rows:
                r = rows[k]
                band = r.get("grid_band", [[[None] * len(grid)] * 2])[0]
                for i, c in enumerate(grid):
                    w.writerow([r["label"], c, r["grid"][0][i], band[0][i], band[1][i]])


def saving_by_nines(run, out, name):
    rows = run["rows"]
    keys = sorted((k for k in SHOWN if k in rows), key=lambda k: -rows[k]["targets"]["0.1"]["saving"])
    n = len(keys)
    fig = plt.figure(figsize=(W, 6.2))
    ax = fig.add_axes([0.33, 0.33, 0.62, 0.45])
    bare(ax)
    ax.set_xlim(0, 0.7); ax.set_xticks([0, .2, .4, .6]); ax.xaxis.set_major_formatter(PCT)
    ax.set_xlabel(f"Saving vs always using {run['pair']['strong']}, at one nine", fontsize=TEXT, color=INK2, labelpad=8)
    ax.set_ylim(n - 0.4, -1.1)
    for ref, lab in (("random", "random"), ("oracle", "oracle")):
        s = rows[ref]["targets"]["0.1"]["saving"]
        ax.axvline(s, color=INK3, linewidth=1.2, linestyle=(0, (4, 3)), zorder=0)
        ax.text(s, -0.85, f"{lab} {pct(s)}", fontsize=SMALL, color=INK3, ha="center", va="center",
                bbox=dict(boxstyle="square,pad=0.2", facecolor=BG, edgecolor="none"))
    for i, k in enumerate(keys):
        s = rows[k]["targets"]["0.1"]
        lo, hi = s["saving_ci90"]
        ax.plot([lo, hi], [i, i], color=INK3, linewidth=1.5, solid_capstyle="round", zorder=1)
        ok = s["status"] == "ok"
        dot = ax.scatter([s["saving"]], [i], s=70, zorder=3, linewidth=2,
                         color=GOOD if ok else BG, edgecolor=GOOD if ok else INK2)
        tip(dot, f"{rows[k]['label']}: saving {pct(s['saving'])} ({pct(lo)} to {pct(hi)}), "
                 f"regression {pct(s['regression'])}, {'meets one nine' if ok else s['status']}")
        ax.text(hi + 0.015, i, pct(s["saving"]), fontsize=SMALL, color=INK2, va="center")
    ax.set_yticks(range(n)); ax.set_yticklabels([rows[k]["label"] for k in keys], color=INK, fontsize=TEXT)
    # the legend for the dots, then two and three nines as text badges
    y0 = 0.17
    fig.text(0.33, y0 + 0.055, "●", color=GOOD, fontsize=TEXT, va="center")
    fig.text(0.36, y0 + 0.055, "meets one nine", color=INK2, fontsize=SMALL, va="center")
    fig.text(0.58, y0 + 0.055, "○", color=INK2, fontsize=TEXT + 2, va="center")
    fig.text(0.61, y0 + 0.055, "unresolved: interval crosses 10%", color=INK2, fontsize=SMALL, va="center")
    reached = [k for k in keys if rows[k]["targets"]["0.01"]["status"] != "not reached"]
    two = (f"{len(reached)} routers reach it" if reached else "no router reaches it") + \
          f", oracle {pct(rows['oracle']['targets']['0.01']['saving'])}"
    three = f"can't resolve: needs ~3,000 items strong passes (we have {run['n_strong_pass']:,})"
    for j, (lab, text, edge) in enumerate((("2 nines", two, BAD), ("3 nines", three, INK3))):
        y = y0 - 0.075 * j - 0.02
        fig.text(0.03, y, lab, color=INK, fontsize=SMALL, va="center", fontweight="semibold")
        fig.text(0.16, y, text, color=INK2, fontsize=SMALL, va="center",
                 bbox=dict(boxstyle="round,pad=0.35", facecolor=BG, edgecolor=edge, linewidth=1.2))
    best = rows[keys[0]]["targets"]["0.1"]["saving"]
    heading(fig, f"Routing saves up to {pct(best)} at one nine, nothing at two",
            f"Threshold: cheapest whose 95% Clopper-Pearson bound is under 10%. Bars: 90% intervals.", 0.97)
    save(fig, out, name)
    with open(out / f"{name}.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["router", "target_regression", "saving", "saving_lo90", "saving_hi90", "regression", "status"])
        for k in keys + ["random", "oracle"]:
            for t, s in rows[k]["targets"].items():
                ci = s.get("saving_ci90") or [None, None]
                w.writerow([rows[k]["label"], t, s["saving"], ci[0], ci[1], s["regression"], s.get("status") or "reference"])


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
