# /// script
# requires-python = ">=3.11"
# dependencies = ["matplotlib>=3.9", "numpy", "pyyaml"]
# ///
"""Charts for the auto mode post from results.json files (see SCHEMA.md).

uv run plots.py --public results/public.json [--champagne results/champagne.json] --out DIR
uv run plots.py --demo --out DIR   # illustrative data, watermarked, for checking the look
"""
import argparse, json, math, pathlib, random
import yaml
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
REGISTRY = yaml.safe_load((pathlib.Path(__file__).resolve().parent.parent / "decision_models.yaml").read_text())["models"]
DM_ROWS = [f"{d['id']}/{d['sets'][0]}" for d in REGISTRY if d.get("sets")]  # each decision model's router row


def with_registry(rows):
    """A presentation order of router rows, with every registered decision model's row that it lacks put in
    before Semantic Router, so a new decision_models.yaml entry shows up with no code edit."""
    i = rows.index("sr")
    return rows[:i] + [k for k in DM_ROWS if k not in rows] + rows[i:]


NAMES = {**{d["id"]: d["name"] for d in REGISTRY}, "sr": "Semantic Router", "bge": "BGE embedding",
         "features": "Prompt features", "dataset": "Dataset only", "random": "Random", "oracle": "Oracle",
         "cascade": "Cascade, perfect verifier"}
TRAINED = {"karpo-4b/probe": "karpo 4B, probe", "karpo-4b/ft": "karpo 4B, fine-tuned",
           "qwen3-0.6b/ft": "Qwen3-0.6B, trained on outcomes",  # trained rows (bench nines.py TRAINED)
           "stack/xgb": "XGBoost stack", "stack/xgb-nodm": "XGBoost stack, no decision models",
           "stack/logreg": "Logistic stack"}  # stacked rows (bench stack.py ROWS)


def name(k):
    """The post's name for a router id ("karpo-4b/nine", "sr +dataset", ...)."""
    plus = k.endswith(" +dataset")
    if k in TRAINED:
        return TRAINED[k]
    return NAMES[k.replace(" +dataset", "").split("/")[0]] + (" + dataset" if plus else "")


FRACTIONS = [(0.2, "a fifth"), (0.25, "a quarter"), (1 / 3, "a third"), (0.4, "two fifths"), (0.5, "half"),
             (0.6, "three fifths"), (2 / 3, "two thirds"), (0.75, "three quarters")]


def most_of(v):
    """A title's share in words: "about half", "a little over half", else the nearest rough fraction."""
    return "about half" if 0.45 <= v < 0.55 else "a little over half" if 0.55 <= v < 0.65 else f"about {fraction(v)}"


def fraction(v):
    """A share in plain words: the nearest of a few rough fractions."""
    return min(FRACTIONS, key=lambda f: abs(f[0] - v))[1]


def shares(run, k):
    """Saving at 90% kept as a share of the pair's possible saving (a perfect router's), with its interval."""
    t, top = run["rows"][k]["targets"]["0.1"], run["rows"]["oracle"]["targets"]["0.1"]["saving"]
    return t["saving"] / top, [v / top for v in t.get("saving_ci90") or [t["saving"]] * 2], t


GOOD, BAD = "#0aac23", "#dc3c3d"  # dataviz status palette: good, critical; always with a marker and a label
W = 7.2                           # inches; at 100 px per inch, the blog's 720 px
TEXT, SMALL, HEAD = 11, 10.5, 13.5  # points; 10.5 pt is 14.6 px at 720 px


# The post's figures are drawn for a phone first: 5.4 in wide, so on a 375 px screen (335 px of column) the
# smallest text, 11 pt, is still 9.5 px, and on the 720 px desktop column it is 20 px.
MW = 5.4
MTEXT, MSMALL, MHEAD = 12.5, 11, 15.5
# Validated on the dark surface (#001D2F) with the dataviz validator, all pairs: aqua (cheap model, nothing lost),
# status critical red (a task lost) and violet (sent to the frontier model). The site's green and red fail it
# side by side (deutan Delta E 4.0), so green is not used next to red.
ROUTER_INK, SOLVED, LOST, FRONTIER = "#338ced", "#00a888", BAD, "#9887ef"
TRACK = "#0B2A3F"                 # a row's faint track, lighter than the gridlines


def page(h, title, subtitle, source):
    """A phone-first figure h inches tall: the finding as the title, one sentence under it saying what is
    measured, and a small Source line at the bottom. Returns (fig, top, bottom): top is the inches left above the
    plot area, and bottom, the inches the Source line takes; place axes with at()."""
    import textwrap
    fig = plt.figure(figsize=(MW, h))
    t, s = textwrap.fill(title, 42), textwrap.fill(subtitle, 60)
    y = h - 0.22
    fig.text(0.2 / MW, y / h, t, fontfamily=TITLE_FONT, fontsize=MHEAD, color=INK, va="top", linespacing=1.15)
    y -= (t.count("\n") + 1) * MHEAD * 1.2 / 72 + 0.1
    fig.text(0.2 / MW, y / h, s, fontsize=MSMALL, color=INK2, va="top", linespacing=1.3)
    y -= (s.count("\n") + 1) * MSMALL * 1.35 / 72 + 0.25
    src = textwrap.fill("Source: " + source, 66)
    fig.text(0.2 / MW, 0.12 / h, src, fontsize=MSMALL - 1, color=INK3, va="bottom")
    return fig, y, 0.12 + (src.count("\n") + 1) * (MSMALL - 1) * 1.3 / 72 + 0.2


def at(fig, left, bottom, width, height):
    """Axes placed in inches."""
    W_, H_ = fig.get_size_inches()
    return fig.add_axes([left / W_, bottom / H_, width / W_, height / H_])


def callout(ax, text, xy, xytext, ha="left", va="center", relpos=(0.5, 0.5)):
    """A plain-words note with a thin leader line to the thing to notice, leaving the text at relpos."""
    ax.annotate(text, xy=xy, xytext=xytext, ha=ha, va=va, fontsize=MSMALL, color=INK, linespacing=1.25,
                arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8, shrinkA=3, shrinkB=2, relpos=relpos),
                annotation_clip=False)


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
    if a.champagne:
        ch = json.load(open(a.champagne))
        dots(ch["routers"], ch["meta"], out, "agent-traffic", "On our agent traffic")


if __name__ == "__main__":
    main()
