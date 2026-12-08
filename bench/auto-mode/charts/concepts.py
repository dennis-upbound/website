# /// script
# requires-python = ">=3.11"
# dependencies = ["matplotlib>=3.9", "numpy", "pyyaml"]
# ///
"""Two concept figures for the auto mode post, both from real data, into results/.

uv run charts/concepts.py [--out DIR]     # default: results/

  router-sees  the ten example requests (examples/examples.yaml) against each decision model's yes/no answers
               (examples/answers.json), and the route each model picked in the smoke test (examples/smoke.json)
  waffle       100 real test requests of the 9,095-item pair (results/second-pair-n9095/waffle.json, from the
               bench's waffle.py) in a 10 x 10 grid, three times: where Random, the best learned router and a
               perfect router send each one at 90% kept
Each writes SVG, PNG and a CSV table view.
"""
import csv, json, pathlib

import numpy as np
import yaml
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import FancyBboxPatch

import plots
from plots import BAD, BG, GOOD, GRID, HEAD, INK, INK2, INK3, SMALL, TEXT, TITLE_FONT, W, fraction, heading, plt

HERE = pathlib.Path(__file__).resolve().parent.parent
OUT = HERE / "results"
SHORT = {"arithmetic": "17 × 23", "rename": "rename a variable", "summary": "summarize a paragraph",
         "regex": "ZIP code regex", "failing-test": "fix a flaky test", "refactor": "share retry logic",
         "proof": "prove a theorem", "vague": "make the dashboard better", "design": "plan a GPU migration",
         "sql": "top customers in SQL"}
QUESTIONS = {"steps": "several steps", "exact": "exact result", "code": "writes code", "multi_place": "several places",
             "specialist": "specialist", "constraints": "constraints", "long_context": "long context",
             "underspecified": "underspecified", "expert_time": "over ten minutes", "direct": "needs a frontier model"}
MODELS = [("karpo-decision-4B", "karpo 4B", "karpo 4B"),  # answers.json key, smoke.json key, the post's name
          ("OTel-2.0-Decision-26B-A4B", "OTel 26B", "OTel-Decision 26B")]
CHEAP, STRONG = "ml-team/mimo", "ml-team/opus"
SEQ = LinearSegmentedColormap.from_list("seq", [GRID, "#9FD8FF"])  # one hue, dark to light on the dark surface


def chip(ax, x, y, text, strong):
    """A route chip: filled for the strong model, outlined for the cheap one; the text names it."""
    ax.add_patch(FancyBboxPatch((x - 0.42, y - 0.3), 0.84, 0.6, boxstyle="round,pad=0,rounding_size=0.15",
                                facecolor=INK3 if strong else BG, edgecolor=INK3, linewidth=1.2))
    ax.text(x, y, text, ha="center", va="center", fontsize=SMALL - 1.5, color=BG if strong else INK)


def router_sees():
    ex = yaml.safe_load((HERE / "examples" / "examples.yaml").read_text())
    ans = json.loads((HERE / "examples" / "answers.json").read_text())
    smoke = json.loads((HERE / "examples" / "smoke.json").read_text())
    ids, qs = [e["id"] for e in ex], list(QUESTIONS)
    route = {m: {r["id"]: r["model"] == STRONG for r in smoke[m]} for _, m, _ in MODELS}
    split = [i for i in ids if len({route[m][i] for _, m, _ in MODELS}) > 1]
    fig = plt.figure(figsize=(W, 7.2))
    axes = [fig.add_axes([0.25 + j * 0.3, 0.26, 0.27, 0.56]) for j in range(2)]
    for ax, (key, _, label) in zip(axes, MODELS):
        M = np.array([[ans[key][i][q] for q in qs] for i in ids])
        ax.imshow(M, cmap=SEQ, vmin=0, vmax=1, aspect="auto")
        ax.set_xticks(range(len(qs)), [QUESTIONS[q] for q in qs], rotation=90, fontsize=SMALL - 1.5, color=INK2)
        ax.set_yticks(range(len(ids)), [SHORT[i] for i in ids] if ax is axes[0] else [], fontsize=SMALL, color=INK)
        ax.tick_params(length=0, pad=4)
        ax.axvline(len(qs) - 1.5, color=BG, linewidth=3)  # the routing question stands apart from the nine
        for s in ax.spines.values():
            s.set_visible(False)
        ax.set_title(label, fontsize=TEXT, color=INK, pad=8)
    rax = fig.add_axes([0.85, 0.26, 0.13, 0.56])
    rax.set_xlim(-0.5, 1.5); rax.set_ylim(len(ids) - 0.5, -0.5); rax.axis("off")
    for j, (_, m, _) in enumerate(MODELS):
        rax.text(j, -0.75, m.split()[0], ha="center", va="bottom", fontsize=SMALL - 1.5, color=INK2)
        for i, k in enumerate(ids):
            chip(rax, j, i, "Opus" if route[m][k] else "MiMo", route[m][k])
    rax.text(0.5, -1.3, "Route", ha="center", va="bottom", fontsize=TEXT, color=INK)
    cax = fig.add_axes([0.25, 0.03, 0.25, 0.016])
    cb = fig.colorbar(plt.cm.ScalarMappable(cmap=SEQ, norm=plt.Normalize(0, 1)), cax=cax, orientation="horizontal")
    cb.set_ticks([0, 0.5, 1], labels=["no", "unsure", "yes"]); cb.outline.set_visible(False)
    cax.tick_params(length=0, labelsize=SMALL - 1.5, labelcolor=INK2)
    fig.text(0.52, 0.038, "the model's probability of yes", fontsize=SMALL - 1.5, color=INK2, va="center")
    caption = ("Both decision models agree on the rest." if not split else "The two decision models split on " +
               " and ".join(f"“{SHORT[i]}”" for i in split) + ".")
    heading(fig, "Small, clear requests go to the cheap model", caption, 0.97)
    plots.save(fig, OUT, "router-sees")
    with open(OUT / "router-sees.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["request", "model"] + qs + ["route"])
        for key, m, label in MODELS:
            for i in ids:
                w.writerow([SHORT[i], label] + [ans[key][i][q] for q in qs] + ["Opus" if route[m][i] else "MiMo"])
    return split


def waffle():
    W_ = json.loads((HERE / "results" / "second-pair-n9095" / "waffle.json").read_text())
    it = W_["items"]
    panels = [("random", "Random"), ("best", f"Best router: {plots.name(W_['best'])}"), ("perfect", "Perfect router")]
    cs = sum(x["cost_strong"] for x in it)
    saving = lambda r: 1 - sum(x["cost_strong"] if x[r] else x["cost_cheap"] for x in it) / cs
    share = {r: saving(r) / saving("perfect") for r, _ in panels}
    words = {r: "all of it" if share[r] > 0.97 else f"about {fraction(share[r])}" for r, _ in panels}
    fig = plt.figure(figsize=(W, 4.4))
    rows = []
    for j, (r, label) in enumerate(panels):
        ax = fig.add_axes([0.03 + j * 0.33, 0.27, 0.28, 0.28 * W / 4.4])
        ax.set_xlim(-0.6, 9.6); ax.set_ylim(9.6, -0.6); ax.set_aspect("equal"); ax.axis("off")
        n = {"saved": 0, "lost": 0, "strong": 0}
        for i, x in enumerate(it):
            cx, cy = i % 10, i // 10
            if x[r]:
                state = "strong"
                ax.add_patch(plt.Rectangle((cx - 0.4, cy - 0.4), 0.8, 0.8, facecolor="none", edgecolor=INK3, linewidth=1))
            elif x["cheap"] < 1 and x["strong"] == 1:  # the strong model would have solved it: a lost task
                state = "lost"
                ax.add_patch(plt.Rectangle((cx - 0.4, cy - 0.4), 0.8, 0.8, facecolor=BAD, edgecolor=BAD, linewidth=1))
                ax.plot([cx - 0.25, cx + 0.25], [cy - 0.25, cy + 0.25], color=BG, linewidth=1.6)
                ax.plot([cx - 0.25, cx + 0.25], [cy + 0.25, cy - 0.25], color=BG, linewidth=1.6)
            else:
                state = "saved"
                ax.add_patch(plt.Rectangle((cx - 0.4, cy - 0.4), 0.8, 0.8, facecolor=GOOD, edgecolor=GOOD, linewidth=1))
            n[state] += 1
            rows.append([label, x["id"], cx, cy, state])
        ax.text(4.5, -1.0, label, ha="center", va="bottom", fontsize=TEXT, color=INK)
        ax.text(4.5, 10.2, f"saves {words[r]}" + (" of what's possible" if r == "random" else ""),
                ha="center", va="top", fontsize=SMALL, color=INK2)
        ax.text(4.5, 11.3, f"{n['saved']} cheap, {n['lost']} lost, {n['strong']} strong", ha="center", va="top",
                fontsize=SMALL - 1.5, color=INK3)
    from matplotlib.lines import Line2D
    keyh = [Line2D([], [], marker="s", color="none", markerfacecolor=GOOD, markeredgecolor=GOOD, markersize=9),
            Line2D([], [], marker="X", color="none", markerfacecolor=BAD, markeredgecolor=BAD, markersize=9),
            Line2D([], [], marker="s", color="none", markerfacecolor="none", markeredgecolor=INK3, markersize=9)]
    fig.legend(keyh, ["cheap model, nothing lost", "cheap model, a task lost", "strong model"], loc="lower left",
               bbox_to_anchor=(0.02, 0.0), ncol=3, frameon=False, labelcolor=INK2, fontsize=SMALL)
    heading(fig, "A perfect router sends far more requests to the cheap model, and loses none",
            f"{W_['n']} real requests, the same in each panel. Each router keeps 90% of what the strong model solves.", 0.97)
    plots.save(fig, OUT, "waffle")
    with open(OUT / "waffle.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["panel", "id", "column", "row", "state"])
        w.writerows(rows)
    return share, words


if __name__ == "__main__":
    import sys
    if "--out" in sys.argv:
        OUT = pathlib.Path(sys.argv[sys.argv.index("--out") + 1])
    print(router_sees())
    if (HERE / "results" / "second-pair-n9095" / "waffle.json").exists():
        print(waffle())
