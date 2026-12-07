# /// script
# requires-python = ">=3.11"
# dependencies = ["matplotlib>=3.9", "numpy"]
# ///
"""Quality-target charts for the auto mode post, from the bench's results/nines.json and
results/threshold-transfer.json.

uv run nines_charts.py --bench ../results --out DIR

Writes, each as SVG (hover tooltips through <title>) and PNG, with a CSV table view beside it:
  pareto           cost share of always-strong against regression rate in nines, per router, with 90%
                   refit-bootstrap bands, the frontier across routers, and reference points; a second
                   panel shows the net shortfall. pareto-second-pair is the same for the second pair.
  saving-by-nines  saving vs always-strong at each regression target, routers x targets.
  threshold-transfer  target strong share against the realized share, per cut method.
"""
import argparse, csv, json, pathlib, re
import numpy as np
import plots  # the site's surfaces, inks, fonts and frame()
from plots import AXIS, BG, GRID, INK, INK2, INK3, PCT, TITLE_FONT, frame, plt

# Fixed categorical order, validated on the dark surface #001D2F with the dataviz validator.
ROUTER = {"karpo-4b/nine": "#AD7BFC", "otel-26b/nine": "#e76624", "sr": "#1FA897", "bge": "#d28e05",
          "features": "#338ced", "dataset": "#e24d8b"}
FLOOR = 1e-3  # three nines; anything better is drawn at the floor and marked
NINES = [(1, "0 nines"), (0.1, "1 nine (90%)"), (0.01, "2 nines (99%)"), (0.001, "3 nines (99.9%)")]
TIPS = {}


def tip(artist, text):
    gid = f"tip{len(TIPS)}"
    artist.set_gid(gid)
    TIPS[gid] = text


def save(fig, out, name):
    for ext in ("svg", "png"):
        fig.savefig(out / f"{name}.{ext}", dpi=200, bbox_inches="tight", pad_inches=0.25)
    plt.close(fig)
    svg = out / f"{name}.svg"
    s = svg.read_text()
    for gid, text in TIPS.items():  # a <title> inside each tagged group is the hover tooltip
        s = s.replace(f'<g id="{gid}">', f'<g id="{gid}"><title>{text}</title>', 1)
    svg.write_text(s)
    TIPS.clear()


def nines_of(r):
    return "≥ 3" if r <= FLOOR else f"{-np.log10(max(r, 1e-9)):.1f}"


def nines_axis(ax, ylabel):
    ax.set_yscale("log")
    ax.set_ylim(1, FLOOR * 0.7)  # inverted: fewer regressions is up
    ax.set_yticks([v for v, _ in NINES]); ax.set_yticklabels([l for _, l in NINES])
    ax.yaxis.set_minor_locator(plt.matplotlib.ticker.NullLocator())
    for i, (hi, _) in enumerate(NINES[:-1]):  # one band per nine, alternating
        if i % 2 == 0:
            ax.axhspan(hi, NINES[i + 1][0], color=GRID, alpha=0.35, zorder=0, linewidth=0)
    ax.set_xlim(0, 1.0); ax.xaxis.set_major_formatter(PCT); ax.set_xticks([0, .2, .4, .6, .8, 1])
    ax.set_ylabel(ylabel)


def pareto(run, out, name, title):
    grid = np.array(run["grid"])
    rows = run["rows"]
    fig, axes = plt.subplots(1, 2, figsize=(14, 6.6), sharex=True, sharey=True)
    fig.subplots_adjust(wspace=0.06)
    for p, (ax, sub) in enumerate(zip(axes, ["Regression rate: strong passes, the router fails", "Net shortfall: 1 − quality / always strong"])):
        frame(ax, f"Cost, as a share of always using {run['pair']['strong']}", "")
        nines_axis(ax, "Quality, in nines" if p == 0 else "")
        ax.set_title(sub, fontsize=12, color=INK2, fontweight="normal")
        if p == 1:  # keep the panels' 100% and 0% from touching
            ax.set_xticks([.2, .4, .6, .8, 1])
        handles, labels = [], []
        for k, color in ROUTER.items():
            if k not in rows:
                continue
            r = rows[k]
            y = np.clip(np.array(r["grid"][p], float), FLOOR, 1)
            lo, hi = (np.clip(np.array(b, float), FLOOR, 1) for b in r["grid_band"][p])
            ax.fill_between(grid, lo, hi, color=color, alpha=0.08, linewidth=0, step="post", zorder=1)
            ln, = ax.step(grid, y, where="post", color=color, linewidth=2, zorder=3)
            tip(ln, f"{r['label']}: regression at each cost, 90% refit-bootstrap band")
            handles.append(ln); labels.append(r["label"])
        rnd = np.clip(np.array(rows["random"]["grid"][p], float), FLOOR, 1)
        ln, = ax.step(grid, rnd, where="post", color=INK3, linewidth=1.5, linestyle=(0, (4, 4)), zorder=2)
        tip(ln, "Random routing"); handles.append(ln); labels.append("Random")
        if p == 0:  # the frontier across routers, with its per-draw band
            f = np.clip(np.array(run["frontier"]["regression"], float), FLOOR, 1)
            flo, fhi = (np.clip(np.array(b, float), FLOOR, 1) for b in run["frontier"]["band"])
            ax.fill_between(grid, flo, fhi, color=INK, alpha=0.10, linewidth=0, step="post", zorder=1)
            ln, = ax.step(grid, f, where="post", color=INK, linewidth=4, alpha=0.85, zorder=4)
            tip(ln, "Pareto frontier across routers (per-draw 90% band)"); handles.append(ln); labels.append("Frontier")
        pts = [("Always cheap", run["always_cheap"]), ("Always strong", run["always_strong"]),
               ("Oracle", rows["oracle"]["targets"]["0.1"])]
        for lab, a in pts:
            x = 1 - a["saving"]
            yv = a["regression"] if p == 0 else 1 - a["net"]
            sc = ax.scatter([x], [max(yv, FLOOR)], s=80, marker="D", color=INK2, edgecolor=BG, linewidth=2, zorder=5)
            tip(sc, f"{lab}: cost {x:.0%}, {'regression' if p == 0 else 'net shortfall'} {yv:.2%}, nines {nines_of(yv)}")
            off = {"Always cheap": (10, -16), "Always strong": (-10, -16), "Oracle": (10, -16)}[lab]
            ax.annotate(lab + (" (≥ 3 nines)" if yv <= FLOOR else ""), (x, max(yv, FLOOR)), xytext=off,
                        textcoords="offset points", fontsize=10, color=INK2, ha="right" if off[0] < 0 else "left")
        if p == 0:
            fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, -0.1), ncol=len(labels),
                       frameon=False, labelcolor=INK2, fontsize=10)
    fig.suptitle(title, x=0.06, ha="left", fontfamily=TITLE_FONT, fontsize=15, color=INK)
    save(fig, out, name)
    with open(out / f"{name}.csv", "w", newline="") as fh:  # the table view
        w = csv.writer(fh)
        w.writerow(["router", "cost_share", "regression", "regression_lo90", "regression_hi90", "net_shortfall"])
        for k in list(ROUTER) + ["random"]:
            if k in rows:
                r = rows[k]
                band = r.get("grid_band", [[[None] * len(grid)] * 2] * 2)[0]
                for i, c in enumerate(grid):
                    w.writerow([r["label"], c, r["grid"][0][i], band[0][i], band[1][i], r["grid"][1][i]])


def saving_by_nines(run, out, name):
    targets = [t for t in ("0.1", "0.05", "0.01")]
    keys = [k for k in ROUTER if k in run["rows"]] + ["random", "oracle"]
    fig, axes = plt.subplots(1, len(targets), figsize=(15, 0.5 * len(keys) + 1.8), sharey=True)
    for ax, t in zip(axes, targets):
        frame(ax, "Saving vs always-strong", "")
        ax.grid(True, axis="x", color=GRID); ax.grid(False, axis="y")
        for i, k in enumerate(keys):
            r = run["rows"][k]; s = r["targets"][t]
            color = ROUTER.get(k, INK2)
            if "saving_ci90" in s:
                lo, hi = s["saving_ci90"]
                ax.plot([lo, hi], [i, i], color=color, linewidth=2, solid_capstyle="round", zorder=2)
            dot = ax.scatter([s["saving"]], [i], s=70, color=color, edgecolor=BG, linewidth=2, zorder=3)
            status = s.get("status", "bound")
            tip(dot, f"{r['label']}, target {float(t):.0%} regression: saving {s['saving']:.1%}"
                     + (f" [{s['saving_ci90'][0]:.1%}, {s['saving_ci90'][1]:.1%}] 90%" if "saving_ci90" in s else "")
                     + f", regression {s['regression']:.2%}, {status}")
            if status not in ("ok", "bound"):
                ax.text(0.98, i, status, va="center", ha="right", fontsize=10, color=INK3)
        ax.set_yticks(range(len(keys))); ax.set_yticklabels([run["rows"][k]["label"] for k in keys], color=INK)
        ax.set_ylim(len(keys) - 0.5, -0.5)
        ax.set_xlim(0, 1); ax.xaxis.set_major_formatter(PCT); ax.set_xticks([0, .25, .5, .75, 1])
        n = {"0.1": "1 nine, under 10% regressed", "0.05": "under 5% regressed", "0.01": "2 nines, under 1% regressed"}[t]
        ax.set_title(n.capitalize(), fontfamily=TITLE_FONT, fontsize=13)
    fig.suptitle("Saving at each quality target (cut: 95% Clopper-Pearson bound; bars: 90% bootstrap)",
                 x=0.06, ha="left", fontfamily=TITLE_FONT, fontsize=15, color=INK, y=1.02)
    save(fig, out, name)
    with open(out / f"{name}.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["router", "target_regression", "saving", "saving_lo90", "saving_hi90", "regression", "status"])
        for k in keys:
            for t, s in run["rows"][k]["targets"].items():
                ci = s.get("saving_ci90", [None, None])
                w.writerow([run["rows"][k]["label"], t, s["saving"], ci[0], ci[1], s["regression"], s.get("status", "bound")])


def transfer(tt, out, name, names):
    methods = ["raw", "fitted", "quantile"]
    fig, axes = plt.subplots(1, 3, figsize=(15, 5.2), sharey=True)
    for ax, m in zip(axes, methods):
        frame(ax, "Target share sent to strong (fit half)", "Realized share (scoring half)" if m == "raw" else "")
        ax.plot([0, 1], [0, 1], color=INK3, linewidth=1.2, linestyle=(0, (4, 4)))
        hs, ls = [], []
        for k, color in ROUTER.items():
            runs = tt["runs"].get(k, {}).get(m, [])
            if not runs:
                continue
            sc = ax.scatter([r["target_share"] for r in runs], [r["share"] for r in runs], s=40, color=color,
                            edgecolor=BG, linewidth=1, alpha=0.9, zorder=3)
            tip(sc, f"{names.get(k, k)}, {m}: mean realized − target {np.mean([r['share'] - r['target_share'] for r in runs]):+.0%} over {len(runs)} directions")
            hs.append(sc); ls.append(names.get(k, k))
        ax.set_xlim(0, 1); ax.set_ylim(0, 1)
        ax.xaxis.set_major_formatter(PCT); ax.yaxis.set_major_formatter(PCT)
        ax.set_title({"raw": "P(frontier) at least 0.5, unfitted", "fitted": "Fitted threshold", "quantile": "Same share, by quantile"}[m],
                     fontfamily=TITLE_FONT, fontsize=13)
        ax.legend(hs, ls, loc="upper left", frameon=False, labelcolor=INK2, fontsize=9)
    fig.suptitle("Does a cut carry over to other datasets?", x=0.06, ha="left", fontfamily=TITLE_FONT, fontsize=15, color=INK, y=1.02)
    save(fig, out, name)
    with open(out / f"{name}.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["router", "method", "fit_datasets", "target_share", "realized_share", "saving", "gap"])
        for k, ms in tt["runs"].items():
            for m, runs in ms.items():
                for r in runs:
                    w.writerow([k, m, "+".join(r["fit"]), r["target_share"], r["share"], r["saving"], r["gap"]])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    b, out = pathlib.Path(a.bench), pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    nines = json.loads((b / "nines.json").read_text())
    main_run = nines["frozen pair"]
    pareto(main_run, out, "pareto", f"Cost against quality in nines: {main_run['pair']['cheap']} to {main_run['pair']['strong']}")
    second = nines["second pair"]
    pareto(second, out, "pareto-second-pair", f"Second pair: {second['pair']['cheap']} to {second['pair']['strong']}")
    saving_by_nines(main_run, out, "saving-by-nines")
    transfer(json.loads((b / "threshold-transfer.json").read_text()), out, "threshold-transfer",
             {k: r["label"] for k, r in main_run["rows"].items()})
    print("wrote", sorted(p.name for p in out.iterdir()))


if __name__ == "__main__":
    main()
