"""Writes the auto-low and auto-high rule files: the frozen fitted rule with a threshold that meets two targets.

    python cutoffs.py RULE.json TRAIN.jsonl VALIDATION.jsonl [--low 0.3 --high 0.5 --regression 0.10]

Each line of TRAIN.jsonl is {"answers": <System One answers to the rule's questions>} for one traffic-train
request. VALIDATION.jsonl lines add "cheap_ok" and "strong_ok" (did each model's answer pass).
- Share: the cutoff at which the target share of traffic-train requests scores at or above it (goes to Opus).
- Risk: on traffic validation, the highest cutoff (the cheapest) whose exact binomial (Clopper-Pearson)
  95% upper bound on the regression rate is under the target, on a grid of 200 score quantiles. The
  regression rate is the share of requests the strong model passes that go to the cheap model and fail
  there.
The written threshold is the lower of the two, so both targets hold. Both cutoffs, both targets and the
realized shares go into rule-auto-low.json and rule-auto-high.json beside RULE.json. Commit both files
before the auto runs. Only scores and thresholds leave the inputs, no request text.
"""
import argparse, json, sys
from pathlib import Path

import numpy as np

from bounds import cp_upper

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "automode"))
from decide import rule_score  # noqa: E402


def scores(path: str, rule: dict) -> tuple[np.ndarray, list[dict]]:
    rows = [json.loads(line) for line in open(path)]
    return np.array([rule_score(r["answers"], rule) for r in rows]), rows


def risk_cutoff(s: np.ndarray, cheap_ok: np.ndarray, strong_ok: np.ndarray, target: float) -> tuple[float, float]:
    """(cutoff, Clopper-Pearson 95% upper bound there): the highest grid cutoff with the bound < target."""
    hurt, n = strong_ok & ~cheap_ok, int(strong_ok.sum())  # a regression if this request goes to the cheap model
    for cut in sorted(set(np.quantile(s, np.linspace(0, 1, 200))), reverse=True):
        if (upper := cp_upper(int((hurt & (s < cut)).sum()), n)) < target:
            return float(cut), upper
    return float(s.min()), 0.0  # everything to Opus


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rule")
    ap.add_argument("train")
    ap.add_argument("validation")
    ap.add_argument("--low", type=float, default=0.3, help="target Opus share for auto-low")
    ap.add_argument("--high", type=float, default=0.5, help="target Opus share for auto-high")
    ap.add_argument("--regression", type=float, default=0.10, help="regression-rate target (one nine)")
    a = ap.parse_args()
    rule = json.loads(Path(a.rule).read_text())
    train, _ = scores(a.train, rule)
    val, rows = scores(a.validation, rule)
    cheap_ok = np.array([bool(r["cheap_ok"]) for r in rows])
    strong_ok = np.array([bool(r["strong_ok"]) for r in rows])
    risk, upper = risk_cutoff(val, cheap_ok, strong_ok, a.regression)
    for name, share in (("auto-low", a.low), ("auto-high", a.high)):
        by_share = float(np.sort(train)[::-1][max(round(share * len(train)) - 1, 0)])
        cut = min(by_share, risk)
        rec = {**rule, "threshold": cut, "target_share": share, "share_cutoff": by_share,
               "regression_target": a.regression, "risk_cutoff": risk, "risk_cp95_upper_at_cutoff": upper,
               "train_n": len(train), "train_share": float((train >= cut).mean()),
               "validation_n": len(val), "validation_share": float((val >= cut).mean())}
        out = Path(a.rule).with_name(f"rule-{name}.json")
        out.write_text(json.dumps(rec, indent=1))
        print(f"{name}: threshold={cut:.6f} (share cutoff {by_share:.6f}, risk cutoff {risk:.6f}) "
              f"train_share={rec['train_share']:.3f} validation_share={rec['validation_share']:.3f} -> {out}")


if __name__ == "__main__":
    main()
