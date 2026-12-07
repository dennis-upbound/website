# /// script
# requires-python = ">=3.11"
# dependencies = ["matplotlib>=3.9", "numpy"]
# ///
"""Charts for the auto mode post from results.json files (see SCHEMA.md).

uv run plots.py --public results/public.json [--champagne results/champagne.json] --out DIR
uv run plots.py --demo --out DIR   # illustrative data, watermarked, for checking the look
"""
import argparse, json, math, pathlib, random
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

# Surfaces and inks from the Modelplane site.
BG, PANEL, GRID, AXIS = "#001D2F", "#001D2F", "#183D54", "#2C5067"
INK, INK2, INK3 = "#FFFFFF", "#B0AFCC", "#8B8AAE"
# Categorical slots, validated (dark, surface #001D2F) with the dataviz validator. Fixed order,
# one per router family; a family keeps its color in every chart.
FAMILY = {
    "decision": ("#AD7BFC", "Decision models"),
    "sr": ("#1FA897", "Semantic Router classifier"),
    "cpu": ("#B88A12", "CPU routers"),
    "sr-d3": ("#3FA0F5", "Semantic Router d3"),
    "nemotron": ("#E0645E", "Nemotron"),
    "large": (INK3, "Large model"),
    "reference": (INK2, "Reference"),
}
# The site's fonts: Inter for text, Outfit for titles. Text is drawn as paths, so an SVG in an <img>
# looks the same everywhere.
for f in (pathlib.Path(__file__).parent / "fonts").glob("*.ttf"):
    font_manager.fontManager.addfont(str(f))
FONT, TITLE_FONT = "Inter", "Outfit Medium"
plt.rcParams.update({
    "font.family": FONT, "font.size": 12, "text.color": INK, "axes.labelcolor": INK2,
    "axes.edgecolor": AXIS, "axes.facecolor": PANEL, "figure.facecolor": BG, "savefig.facecolor": BG,
    "xtick.color": INK2, "ytick.color": INK2, "axes.titlesize": 14, "axes.titleweight": "semibold",
    "axes.titlelocation": "left", "axes.titlepad": 16, "svg.fonttype": "path",
})
PCT = matplotlib.ticker.PercentFormatter(1.0, decimals=0)


def frame(ax, xlabel, ylabel):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, pad=6)
    ax.set_xlabel(xlabel, labelpad=8)
    ax.set_ylabel(ylabel, labelpad=8)


def watermark(fig, meta):
    if meta.get("illustrative"):
        fig.text(0.5, 0.5, "ILLUSTRATIVE DATA, NOT RESULTS", ha="center", va="center",
                 fontsize=26, color="#E0645E", alpha=0.35, rotation=20, weight="bold")


def save(fig, out, name):
    for ext in ("svg", "png"):
        fig.savefig(out / f"{name}.{ext}", dpi=200, bbox_inches="tight", pad_inches=0.25)
    plt.close(fig)


def curves(res, out, name):
    """Quality (gap recovered) against cost, both 0-100% on every slice, so panels compare."""
    fig, ax = plt.subplots(figsize=(9, 6))
    frame(ax, f"Cost, as a share of always using {res['meta']['strong']}",
          f"Quality gap recovered, {res['meta']['cheap']} → {res['meta']['strong']}")
    ax.plot([0, 1], [0, 1], color=INK3, linestyle=(0, (4, 4)), linewidth=1.5)
    ax.text(0.66, 0.58, "random", color=INK3, fontsize=11, ha="left", va="top")
    ax.axhline(0.8, color=AXIS, linewidth=1)
    ax.text(0.005, 0.815, "80% of the gap", color=INK3, fontsize=11)
    shown = [r for r in res["routers"] if r.get("headline") and r.get("curve")]
    for r in shown:
        color, _ = FAMILY[r["family"]]
        x, y = zip(*r["curve"])
        dashed = r["family"] == "reference"
        ax.plot(x, y, color=color, linewidth=2, linestyle=(0, (2, 2)) if dashed else "-", zorder=3)
        if r.get("cpt80") and not dashed:  # where the curve reaches 80% of the gap
            ax.scatter([r["cpt80"]["est"]], [0.8], s=64, color=color, edgecolor=BG, linewidth=2, zorder=4)
    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(-0.02, max(1.02, max((max(c[1] for c in r["curve"]) for r in shown), default=1) + 0.04))
    ax.xaxis.set_major_formatter(PCT); ax.yaxis.set_major_formatter(PCT)
    ax.set_xticks([0, .2, .4, .6, .8, 1]); ax.set_yticks([0, .2, .4, .6, .8, 1])
    handles = [matplotlib.lines.Line2D([], [], color=FAMILY[r["family"]][0], linewidth=2.5,
               linestyle=(0, (2, 2)) if r["family"] == "reference" else "-") for r in shown]
    ax.legend(handles, [r["label"] for r in shown], loc="lower right", frameon=False,
              labelcolor=INK2, fontsize=11)
    ax.set_title(fontfamily=TITLE_FONT, label="Quality against cost" + (" on our agent traffic" if res["slice"] == "champagne" else ""))
    watermark(fig, res["meta"])
    save(fig, out, name)


def dots(routers, meta, out, name, title, key="cpt80"):
    """Cost at 80% gap recovered with 95% intervals, sorted, on a fixed 0-100% axis."""
    rows = [r for r in routers if r.get(key) is not None and r["family"] != "reference"]
    rows.sort(key=lambda r: r[key]["est"])
    missed = [r for r in routers if r.get(key) is None and r["family"] != "reference"]
    n = len(rows) + len(missed)
    fig, ax = plt.subplots(figsize=(9, 0.48 * n + 1.6))
    frame(ax, f"Cost to recover 80% of the gap, as a share of always using {meta['strong']}", "")
    ax.grid(True, axis="x", color=GRID); ax.grid(False, axis="y")
    for i, r in enumerate(rows):
        c, _ = FAMILY[r["family"]]
        e = r[key]
        ax.plot([e["lo"], e["hi"]], [i, i], color=c, linewidth=2, solid_capstyle="round", zorder=2)
        ax.scatter([e["est"]], [i], s=70, color=c, edgecolor=BG, linewidth=2, zorder=3)
        ax.text(min(e["hi"] + 0.02, 0.97), i, f"{e['est']:.0%}", va="center", fontsize=11, color=INK2)
    for j, r in enumerate(missed, start=len(rows)):
        ax.text(1.0, j, "never reaches 80%", va="center", ha="right", fontsize=11, color=INK3)
    labels = [r["label"] for r in rows] + [r["label"] for r in missed]
    ax.set_yticks(range(n)); ax.set_yticklabels(labels, color=INK)
    ax.set_ylim(n - 0.5, -0.5)
    ax.set_xlim(0, 1.0); ax.xaxis.set_major_formatter(PCT); ax.set_xticks([0, .2, .4, .6, .8, 1])
    ax.set_title(fontfamily=TITLE_FONT, label=title)
    watermark(fig, meta)
    save(fig, out, name)


def sizes(res, out, name):
    """Cost at 80% against model size; log x with ticks at the sizes we ran."""
    rows = [r for r in res["routers"] if r["family"] in ("decision", "nemotron")
            and r.get("regime") == "questions" and r.get("params_b") and r.get("cpt80")]
    if not rows:
        return
    fig, ax = plt.subplots(figsize=(9, 5.5))
    frame(ax, "Router model size, billions of parameters (log scale)",
          f"Cost to recover 80% of the gap")
    ax.set_xscale("log")
    ax.grid(False, axis="x")  # ticks sit on the models; vertical gridlines would hide the intervals
    for fam in ("decision", "nemotron"):
        pts = sorted((r for r in rows if r["family"] == fam), key=lambda r: r["params_b"])
        if not pts:
            continue
        c, lab = FAMILY[fam]
        xs = [r["params_b"] for r in pts]
        ys = [r["cpt80"]["est"] for r in pts]
        for r in pts:  # 95% interval, a solid bar behind the point
            ax.plot([r["params_b"]] * 2, [r["cpt80"]["lo"], r["cpt80"]["hi"]], color=c,
                    linewidth=1.5, alpha=0.6, solid_capstyle="round", zorder=2)
        if fam == "decision":
            ax.plot(xs, ys, color=c, linewidth=2, zorder=2)
        ax.scatter(xs, ys, s=70, color=c, edgecolor=BG, linewidth=2, zorder=3, label=lab)
        for r in pts:  # names below the interval, clear of the line
            ax.annotate(r.get("model", r["label"]), (r["params_b"], r["cpt80"]["lo"]),
                        xytext=(0, -8), textcoords="offset points", ha="center", va="top",
                        fontsize=10, color=INK2)
    ref = [r for r in res["routers"] if r["family"] == "sr" and r.get("cpt80")]
    if ref:
        best = min(ref, key=lambda r: r["cpt80"]["est"])
        ax.axhline(best["cpt80"]["est"], color=FAMILY["sr"][0], linewidth=1.5, linestyle=(0, (4, 3)), zorder=1)
        ax.annotate(best["label"], (1, best["cpt80"]["est"]), xycoords=("axes fraction", "data"),
                    xytext=(-4, 6), textcoords="offset points", ha="right", va="bottom",
                    fontsize=10, color=INK2)
    allx = [r["params_b"] for r in rows]
    ax.set_xlim(min(allx) / 1.6, max(allx) * 1.6)
    ticks = sorted(set(allx))
    ax.set_xticks(ticks); ax.set_xticklabels([f"{t:g}" for t in ticks])
    ax.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
    ax.set_ylim(0, 1.0); ax.yaxis.set_major_formatter(PCT)
    ax.legend(loc="upper right", frameon=False, labelcolor=INK2, fontsize=11)
    ax.set_title(fontfamily=TITLE_FONT, label="Does a bigger router model route better?")
    watermark(fig, res["meta"])
    save(fig, out, name)


def demo():
    """Illustrative results with the real shape, for checking the charts. Not data."""
    random.seed(7)
    def curve(k):
        xs = [i / 20 for i in range(21)]
        return [[x, min(1.0, (1 - math.exp(-k * x)) / (1 - math.exp(-k)))] for x in xs]
    def est(v, w=0.04):
        return {"est": v, "lo": max(0, v - w), "hi": min(1, v + w)}
    R = [
        dict(id="oracle", label="Oracle", family="reference", headline=True, curve=[[0, 0], [0.3, 1.0], [1, 1.0]], cpt80=None),
        dict(id="dm", label="Decision model, karpo 4B", family="decision", model="karpo 4B", params_b=4.5, regime="questions", headline=True, curve=curve(4.0), cpt80=est(0.40)),
        dict(id="sr", label="Semantic Router classifier", family="sr", headline=True, curve=curve(2.6), cpt80=est(0.52)),
        dict(id="d3", label="Semantic Router d3", family="sr-d3", headline=True, curve=curve(3.5), cpt80=est(0.44)),
        dict(id="emb", label="Sentence embedding", family="cpu", headline=True, curve=curve(2.8), cpt80=est(0.50)),
        dict(id="feat", label="Prompt features", family="cpu", curve=curve(1.6), cpt80=est(0.66)),
        dict(id="large", label="Large model", family="large", curve=curve(4.3), cpt80=est(0.38)),
        dict(id="dm-direct", label="Decision model, direct question", family="decision", model="karpo 4B", regime="direct", curve=curve(2.2), cpt80=est(0.58)),
        dict(id="sr-def", label="Semantic Router, default", family="sr", curve=curve(0.6), cpt80=None),
    ]
    for m, p, v in (("karpo 0.8B", 0.85, 0.55), ("karpo 2B", 2.2, 0.47), ("karpo 9B", 8.4, 0.39), ("OTel 26B", 26, 0.37)):
        R.append(dict(id=m, label=f"Decision model, {m}", family="decision", model=m, params_b=p, regime="questions", cpt80=est(v)))
    R.append(dict(id="nem", label="Nemotron", family="nemotron", model="Nemotron", params_b=12, regime="questions", cpt80=est(0.36)))
    return {"slice": "public", "meta": {"cheap": "MiMo-V2.6-Flash", "strong": "Claude Opus", "n_test": 2140, "illustrative": True}, "routers": R}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--public"); ap.add_argument("--champagne"); ap.add_argument("--out", required=True)
    ap.add_argument("--demo", action="store_true")
    a = ap.parse_args()
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    pub = demo() if a.demo else json.load(open(a.public))
    curves(pub, out, "cost-vs-quality")
    dots(pub["routers"], pub["meta"], out, "cost-at-80", "Cost to reach 80% of the gap, by router")
    dm = [r for r in pub["routers"] if r["family"] == "decision" and r.get("model") == "karpo 4B"]
    if len(dm) > 1:
        dots(dm, pub["meta"], out, "ways-of-asking", "Ways of asking the decision model")
    sizes(pub, out, "router-size")
    if a.champagne:
        ch = json.load(open(a.champagne))
        dots(ch["routers"], ch["meta"], out, "agent-traffic", "On our agent traffic")


if __name__ == "__main__":
    main()
