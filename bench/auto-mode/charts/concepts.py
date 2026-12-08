# /// script
# requires-python = ">=3.11"
# dependencies = ["matplotlib>=3.9", "numpy", "pyyaml"]
# ///
"""Concept figures for the auto mode post, from real data, into results/, drawn for a phone first (plots.page).

uv run charts/concepts.py [--out DIR]     # default: results/

  router-sees  the ten example requests (examples/examples.yaml) against each decision model's yes/no answers
               (examples/answers.json), and the route each model picked in the smoke test (examples/smoke.json)
  waffle       the main pair's test requests (results/waffle.json, from the bench's waffle.py), each square 1% of
               what sending them all to the frontier model would cost, saved or still paid, three times: Random,
               our best router and a perfect router at 90% kept
  lost         where the lost 10% sits by source benchmark on the 9,095-item pair, and what the checker catches
               (results/second-pair-n9095/lost.json, from the bench's lost.py)
Each writes SVG, PNG and a CSV table view.
"""
import csv, json, pathlib, textwrap

import numpy as np
import yaml
from matplotlib.patches import FancyBboxPatch

import plots
from plots import BG, FRONTIER, INK, INK2, INK3, LOST, MSMALL, MTEXT, MW, SOLVED, at, callout, fraction, plt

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
# each source benchmark's name and the kind of task it is
BENCH = {"hle": ("Humanity's Last Exam", "expert questions"), "tau2": ("τ²-bench", "agent tool use"),
         "arc-agi": ("ARC-AGI", "visual puzzles"), "swe-bench": ("SWE-bench Verified", "repository patches"),
         "livecodebench": ("LiveCodeBench", "coding problems"), "livemathbench": ("LiveMathBench", "math problems"),
         "aime": ("AIME", "competition math"), "gpqa": ("GPQA", "science questions"),
         "simpleqa": ("SimpleQA", "fact lookups"), "humaneval": ("HumanEval", "coding problems")}


THRESHOLD = 0.5  # the proxy's P(frontier) threshold in the smoke test (proxy.py THRESHOLD); verify checks every route
YES, UNSURE = 0.67, 0.33  # an answer's probability of yes in words: yes, unsure, no


def word(p):
    return "yes" if p >= YES else "unsure" if p >= UNSURE else "no"


def labels():
    """The request labels the smoke test printed (examples/smoke.py LABELS): the one name for each request in every
    figure and the interactive rows."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("smoke", HERE / "examples" / "smoke.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.LABELS


def router_rows():
    """One row per request, sorted by the two decision models' mean P(frontier): its label, each model's P(frontier)
    and route from the smoke test, the nine answers, and the questions both models lean yes on (the drivers)."""
    ex = yaml.safe_load((HERE / "examples" / "examples.yaml").read_text())
    ans = json.loads((HERE / "examples" / "answers.json").read_text())
    smoke = json.loads((HERE / "examples" / "smoke.json").read_text())
    lab, nine = labels(), [q for q in QUESTIONS if q != "direct"]
    rows = []
    for e in ex:
        i = e["id"]
        per = {}
        for key, m, label in MODELS:
            r = next(r for r in smoke[m] if r["id"] == i)
            per[label] = {"p": r["p"], "route": "Opus" if r["model"] == STRONG else "MiMo",
                          "answers": {q: ans[key][i][q] for q in nine}}
        mean = {q: np.mean([v["answers"][q] for v in per.values()]) for q in nine}
        drivers = [QUESTIONS[q] for q in sorted(nine, key=lambda q: -mean[q]) if mean[q] >= 0.5][:3]
        rows.append({"id": i, "label": lab[i], "models": per, "drivers": drivers,
                     "score": float(np.mean([v["p"] for v in per.values()]))})
    return sorted(rows, key=lambda r: (r["score"], r["id"]))


def chip(ax, x, y, route, w=0.6, h=0.28):
    """A route chip in the waffle's colours: the cheap model's aqua for MiMo, the frontier violet for Opus."""
    ax.add_patch(FancyBboxPatch((x, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=0.06", linewidth=0,
                                facecolor=FRONTIER if route == "Opus" else SOLVED, transform=ax.transData))
    ax.text(x + w / 2, y, route, ha="center", va="center", fontsize=MSMALL - 1, color="#ffffff")


def router_sees():
    rows = router_rows()
    n, rh = len(rows), 1.1  # inches per request row
    fig, y, b0 = plots.page(1.75 + n * rh + 0.75, "Small, exact requests go to the cheap model; multi-step ones go to Opus",
                        f"Each decision model's probability that a request needs a frontier model, against the "
                        f"{THRESHOLD:g} threshold, and the model it routed to. Under each request: the questions both "
                        "models lean yes on.",
                        "our smoke test: ten example requests, written before any were run, sent with model: auto.")
    ax = at(fig, 0, b0, MW, y - b0)  # one canvas in inches
    ax.set_xlim(0, MW); ax.set_ylim(y - b0, 0); ax.axis("off")
    bx, bw, cx = 3.2, 1.2, 4.55  # bar start and width, chip start
    for j, r in enumerate(rows):
        top = j * rh + 0.05
        split = len({v["route"] for v in r["models"].values()}) > 1
        ax.text(0.2, top, textwrap.fill(r["label"], 26), fontsize=MTEXT - 0.5, color=INK, va="top", linespacing=1.15)
        lines = textwrap.fill(r["label"], 26).count("\n") + 1
        dy = top + lines * (MTEXT - 0.5) * 1.2 / 72 + 0.04
        sub = " · ".join(r["drivers"]) or "no question leans yes"
        if split:  # the callout: a rule down the row's left edge and the words, in ink
            ax.plot([0.1, 0.1], [top, top + rh - 0.2], color=INK, linewidth=1.5)
            ax.text(0.2, dy, "the two models disagree", fontsize=MSMALL - 1.5, color=INK, va="top", fontweight="semibold")
            dy += (MSMALL - 1.5) * 1.25 / 72
        ax.text(0.2, dy, textwrap.fill(sub, 38), fontsize=MSMALL - 1.5, color=INK2, va="top", linespacing=1.15)
        for k, (label, v) in enumerate(r["models"].items()):
            yy = top + 0.13 + k * 0.36
            ax.text(bx - 0.06, yy, label.split()[0].split("-")[0], fontsize=MSMALL - 1.5, color=INK2, ha="right", va="center")
            ax.add_patch(plt.Rectangle((bx, yy - 0.07), bw, 0.14, facecolor=plots.TRACK, linewidth=0))
            ax.add_patch(plt.Rectangle((bx, yy - 0.07), max(bw * v["p"], 0.015), 0.14, linewidth=0,
                                       facecolor=FRONTIER if v["route"] == "Opus" else SOLVED))
            ax.plot([bx + bw * THRESHOLD] * 2, [yy - 0.12, yy + 0.12], color=INK, linewidth=1)
            chip(ax, cx, yy, v["route"])
        if j < n - 1:
            ax.plot([0.2, MW - 0.2], [top + rh - 0.1] * 2, color=plots.GRID, linewidth=0.6)
    ax.text(bx + bw * THRESHOLD, -0.12, "threshold", fontsize=MSMALL - 2, color=INK2, ha="center", va="bottom")
    plots.save(fig, OUT, "router-sees", tight=False)
    nine = [q for q in QUESTIONS if q != "direct"]
    with open(OUT / "router-sees.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["order", "id", "request", "model", "p_frontier", "threshold", "route", "drivers"] + nine)
        for j, r in enumerate(rows):
            for label, v in r["models"].items():
                w.writerow([j, r["id"], r["label"], label, v["p"], THRESHOLD, v["route"], " · ".join(r["drivers"])]
                           + [v["answers"][q] for q in nine])
    return [r["id"] for r in rows if len({v["route"] for v in r["models"].values()}) > 1]


NICE = sorted({(1, n) for n in (2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40, 50, 100)} |
              {(a, b) for b in (3, 4, 5) for a in range(2, b)}, key=lambda f: f[0] / f[1])


def in_words(p):
    """A share of requests as a plain "about a in b"."""
    if p == 0:
        return "none"
    a, b = min(NICE, key=lambda f: abs(f[0] / f[1] - p))
    return f"about {a} in {b}"


SPEND = ("saved", "paid")  # waffle.json's spend squares: always-frontier spend saved by the cheap model, or still paid
SPEND_NAME = {"saved": "spend saved", "paid": "spend still paid to the frontier model"}


def square(ax, cx, cy, st):
    ax.add_patch(plt.Rectangle((cx - 0.41, cy - 0.41), 0.82, 0.82, facecolor={"saved": SOLVED, "paid": FRONTIER}[st],
                               linewidth=0))


def lost_words(sp):
    """The lost tasks over the frontier model's passes, as "about 1 in N", or none."""
    return "loses none of the frontier model's wins" if not sp["lost"] else \
        f"loses {in_words(sp['lost'] / sp['strong_pass'])} of the frontier model's wins"


def waffle():
    """Spend, not requests: at a fixed kept share every router loses about the same count, so a count can't show what
    a better router buys. Each square is 1% of what sending every test request to the frontier model would cost."""
    W_ = json.loads((HERE / "results" / "waffle.json").read_text())
    pair, P = W_["pair"], W_["panels"]
    panels = [("random", "Random"), ("best", "Our best router"), ("perfect", "Perfect router")]
    side = 1.75  # inches per 10 x 10 panel
    fig, y, b0 = plots.page(1.6 + 3 * (side + 0.3) + 0.7,
                        f"Our best router saves {fraction(P['best']['spend']['share_of_possible'])} of what a perfect "
                        f"router saves, Random {fraction(P['random']['spend']['share_of_possible'])}",
                        "Each square is 1% of what sending every test request to the frontier model would cost. "
                        "Each router keeps 90% of what the frontier model solves.",
                        f"LLMRouterBench, {pair['cheap']} as the cheap model and {pair['strong']} as the frontier model, "
                        f"{W_['test_items']:,} test requests; routes from 5-fold cross-validation.")
    rows = []
    for j, (r, label) in enumerate(panels):
        sp = P[r]["spend"]
        sq = sp["squares"]
        assert sum(sq.values()) == 100
        top = y - j * (side + 0.3)
        ax = at(fig, 0.25, top - side, side, side)
        ax.set_xlim(-0.5, 9.5); ax.set_ylim(9.5, -0.5); ax.set_aspect("equal"); ax.axis("off")
        for i, st in enumerate(st for st in SPEND for _ in range(sq[st])):
            square(ax, i % 10, i // 10, st)
        tx = at(fig, 0.25 + side + 0.25, top - side, MW - side - 0.7, side)
        tx.axis("off"); tx.set_xlim(0, 1); tx.set_ylim(0, 1)
        tx.text(0, 0.98, label, fontsize=MTEXT, color=INK, va="top", fontweight="semibold")
        whole = "all of the possible saving" if r == "perfect" else \
            f"{fraction(sp['share_of_possible'])} of the possible saving"
        tx.text(0, 0.8, f"saves {sq['saved']}% of the bill,\n{whole}", fontsize=MSMALL, color=INK2, va="top",
                linespacing=1.3)
        tx.text(0.02, 0.47, lost_words(sp).replace(" of the frontier", "\nof the frontier"), fontsize=MSMALL - 1,
                color=INK, va="top", linespacing=1.25,
                bbox=dict(boxstyle="round,pad=0.35", facecolor="none", edgecolor=LOST, linewidth=0.8))
        if j == 0:  # the two states, named once beside the first panel
            for k, st in enumerate(SPEND):
                yy = 0.13 - k * 0.13
                tx.add_patch(plt.Rectangle((0, yy - 0.04), 0.05, 0.08, facecolor={"saved": SOLVED, "paid": FRONTIER}[st],
                             linewidth=0))
                tx.text(0.08, yy, SPEND_NAME[st], fontsize=MSMALL - 1, color=INK2, va="center")
        rows += [[label, SPEND_NAME[st], sq[st], f"{sp['saving']:.6f}", f"{sp['share_of_possible']:.6f}", sp["lost"],
                  sp["strong_pass"]] for st in SPEND]
    plots.save(fig, OUT, "waffle", tight=False)
    with open(OUT / "waffle.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["panel", "state", "squares", "saving", "share_of_possible_saving", "lost_tasks",
                    "frontier_model_passes"])
        w.writerows(rows)
    return {r: P[r]["spend"]["squares"] for r, _ in panels}


def lost():
    L = json.loads((HERE / "results" / "second-pair-n9095" / "lost.json").read_text())
    by, rec, pair = L["by_dataset"], L["recovery"], L["pair"]
    keys = sorted(by, key=lambda d: (-by[d]["lost"], -by[d]["requests"]))
    n = len(keys)
    fig, y, b0 = plots.page(1.7 + 0.5 * n + 0.9, f"Two kinds of task hold {fraction(L['top2_share_of_lost'])} of the "
                        "lost work",
                        f"Of {L['test_items']:,} test requests, the {L['lost']} the frontier model solves but the "
                        "router keeps on the cheap model, which fails them, by source benchmark.",
                        f"LLMRouterBench, {pair['cheap']} as the cheap model and {pair['strong']} as the frontier "
                        f"model; {L['router_label']} at 90% kept, then the karpo 4B checker at its 99%-kept threshold.")
    ax = at(fig, 2.05, b0, MW - 2.35, y - b0)
    ax.axis("off")
    big = max(by[d]["lost"] for d in keys)
    ax.set_xlim(0, big * 1.12); ax.set_ylim(n - 0.5, -0.5)
    g = big * 0.012  # the 2px surface gap between segments
    for i, d in enumerate(keys):
        b = by[d]
        nm, kind = BENCH.get(d, (d, ""))
        ax.text(-big * 0.04, i - 0.08, nm, ha="right", va="bottom", fontsize=MSMALL, color=INK)
        ax.text(-big * 0.04, i - 0.04, f"{b['requests']:,} {kind}", ha="right", va="top",
                fontsize=MSMALL - 1.5, color=INK2)
        c, s = b["caught"], b["lost"] - b["caught"]
        if c:
            ax.barh(i, c, height=0.42, color=FRONTIER, linewidth=0)
        if s:
            ax.barh(i, s - g if c else s, left=c + g if c else 0, height=0.42, color=LOST, linewidth=0)
        ax.text(b["lost"] + big * 0.02, i, f"{b['lost']}", va="center", fontsize=MSMALL, color=INK)
    i0 = keys.index(max(keys, key=lambda d: by[d]["caught"]))
    if by[keys[i0]]["caught"] > big * 0.6:
        ax.text(big * 0.02, i0, "caught and re-sent", va="center", fontsize=MSMALL - 1, color="#ffffff")
    still = [d for d in keys if by[d]["lost"] > by[d]["caught"]]
    if still:  # callouts: what is still lost, what catching costs, and where nothing is lost
        d = max(still, key=lambda d: by[d]["lost"] - by[d]["caught"])
        i = keys.index(d)
        callout(ax, "still lost after the check", (by[d]["lost"] - 0.3, i + 0.21), (big * 0.5, i + 0.95), va="center",
                relpos=(0, 0.5))
    callout(ax, f"the checker catches {rec['lost_caught']} of {L['lost']},\nbut re-sending costs "
            f"{rec['escalation_cost_share_of_saving']:.0%}\nof the saving", (by[keys[3]]["caught"] * 0.8, 3.21),
            (big * 0.36, 4.0), ha="left", va="top", relpos=(0, 1))
    zero = [d for d in keys if by[d]["lost"] == 0]
    if zero:
        d = max(zero, key=lambda d: by[d]["requests"])
        callout(ax, f"none in {BENCH.get(d, (d, d))[1]},\n{fraction(by[d]['requests'] / L['test_items'])} "
                "of all requests", (big * 0.07, keys.index(d)), (big * 0.25, keys.index(d)), va="center")
    plots.save(fig, OUT, "lost", tight=False)
    with open(OUT / "lost.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["benchmark", "kind", "requests", "frontier_solves", "lost", "caught_by_checker", "still_lost"])
        for d in keys:
            b = by[d]
            w.writerow([BENCH.get(d, (d,))[0], BENCH.get(d, (d, ""))[1], b["requests"], b["strong_pass"], b["lost"],
                        b["caught"], b["lost"] - b["caught"]])
    return {d: (by[d]["lost"], by[d]["caught"]) for d in keys}


if __name__ == "__main__":
    import sys
    if "--out" in sys.argv:
        OUT = pathlib.Path(sys.argv[sys.argv.index("--out") + 1])
    print(router_sees())
    if (HERE / "results" / "waffle.json").exists():
        print(waffle())
    if (HERE / "results" / "second-pair-n9095" / "lost.json").exists():
        print(lost())
