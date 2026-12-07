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
    "axes.titlelocation": "left", "axes.titlepad": 16, "svg.fonttype": "path", "svg.hashsalt": "auto-mode",
})
PCT = matplotlib.ticker.PercentFormatter(1.0, decimals=0)
GOOD, BAD = "#0aac23", "#dc3c3d"  # dataviz status palette: good, critical; always with a marker and a label
W = 7.2                           # inches; at 100 px per inch, the blog's 720 px
TEXT, SMALL, HEAD = 11, 10.5, 13.5  # points; 10.5 pt is 14.6 px at 720 px


def bare(ax):
    """No gridlines, no top or right spine."""
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(False)
    ax.tick_params(length=0, pad=6, labelsize=TEXT)


def heading(fig, title, caption, top=0.97):
    """A one-line finding as the title, a small caption under it."""
    fig.text(0.03, top, title, fontfamily=TITLE_FONT, fontsize=HEAD, color=INK, va="top")
    fig.text(0.03, top - 0.055 * 6.4 / fig.get_figheight(), caption, fontsize=SMALL, color=INK2, va="top")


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


def save(fig, out, name, tight=True):
    for ext in ("svg", "png"):
        fig.savefig(out / f"{name}.{ext}", dpi=200, metadata={"Date": None} if ext == "svg" else None, **({"bbox_inches": "tight", "pad_inches": 0.25} if tight else {}))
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
    """Cost at 80% gap recovered with 90% intervals, sorted, on a fixed 0-100% axis."""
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


def asking(rows, meta, out, name):
    """Each way of asking, karpo and OTel side by side per row: saving at 80% of the gap, test split."""
    forms = ["nine questions", "nine questions as scores", "direct question, choice", "direct question, yes/no", "direct question, score"]
    fig = plt.figure(figsize=(W, 5.2))
    ax = fig.add_axes([0.36, 0.14, 0.58, 0.62])
    bare(ax)
    marks = {"karpo-4b": ("o", INK, INK, -0.14), "otel-26b": ("D", BG, INK2, 0.14)}
    lo_all, hi_all = [], []
    for r in rows:
        model, form = r["model"], r["label"].split(", ", 1)[1]
        if form not in forms or r.get("cpt80") is None:
            continue
        m, face, edge, dy = marks[model]
        e = r["cpt80"]  # a cost share; plot the saving
        s, lo, hi = 1 - e["est"], 1 - e["hi"], 1 - e["lo"]
        y = forms.index(form) + dy
        ax.plot([lo, hi], [y, y], color=INK3, linewidth=1.5, solid_capstyle="round", zorder=1)
        ax.scatter([s], [y], marker=m, s=55, color=face, edgecolor=edge, linewidth=1.8, zorder=3)
        lo_all.append(s); hi_all.append(s)
    ax.set_yticks(range(len(forms))); ax.set_yticklabels(forms, color=INK, fontsize=TEXT)
    ax.set_ylim(len(forms) - 0.5, -0.5)
    ax.set_xlim(0, 0.6); ax.set_xticks([0, .2, .4, .6]); ax.xaxis.set_major_formatter(PCT)
    ax.set_xlabel(f"Saving vs always using {meta['strong']}, at 80% of the gap", fontsize=TEXT, color=INK2, labelpad=8)
    from matplotlib.lines import Line2D
    ax.legend([Line2D([], [], marker=marks[k][0], color="none", markerfacecolor=marks[k][1], markeredgecolor=marks[k][2],
                      markersize=8, markeredgewidth=1.8) for k in marks], ["karpo 4B", "OTel 26B"], loc="lower left",
              bbox_to_anchor=(-0.02, 1.0), ncol=2, frameon=False, labelcolor=INK2, fontsize=SMALL)
    heading(fig, f"Every way of asking saves {min(lo_all):.0%} to {max(hi_all):.0%}; none stands out",
            f"Test split, {meta['n_test']:,} items. Bars: 90% intervals.")
    save(fig, out, name, tight=False)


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
        dict(id="emb", label="Sentence embedding", family="cpu", headline=True, curve=curve(2.8), cpt80=est(0.50)),
        dict(id="feat", label="Prompt features", family="cpu", curve=curve(1.6), cpt80=est(0.66)),
        dict(id="large", label="Large model", family="large", curve=curve(4.3), cpt80=est(0.38)),
        dict(id="dm-direct", label="Decision model, direct question", family="decision", model="karpo 4B", regime="direct", curve=curve(2.2), cpt80=est(0.58)),
        dict(id="sr-def", label="Semantic Router, default", family="sr", curve=curve(0.6), cpt80=None),
    ]
    return {"slice": "public", "meta": {"cheap": "MiMo-V2.6-Flash", "strong": "Claude Opus", "n_test": 2140, "illustrative": True}, "routers": R}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--public"); ap.add_argument("--champagne"); ap.add_argument("--out", required=True)
    ap.add_argument("--demo", action="store_true")
    a = ap.parse_args()
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    pub = demo() if a.demo else json.load(open(a.public))
    if a.demo:  # the post's nines charts come from nines_charts.py; these check the look only
        curves(pub, out, "cost-vs-quality")
        dots(pub["routers"], pub["meta"], out, "cost-at-80", "Cost to reach 80% of the gap, by router")
    if pub.get("asking"):  # the narrow questions against the direct question's forms, test split
        asking(pub["asking"], pub["meta"], out, "ways-of-asking")
    if a.champagne:
        ch = json.load(open(a.champagne))
        dots(ch["routers"], ch["meta"], out, "agent-traffic", "On our agent traffic")


if __name__ == "__main__":
    main()
