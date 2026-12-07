"""Writes the auto-low and auto-high rule files: the frozen fitted rule with its threshold set by quantile so
that a target share of traffic-train requests scores at or above it (goes to Opus).

    python cutoffs.py RULE.json TRAIN_ANSWERS.jsonl [--low 0.3 --high 0.5]

TRAIN_ANSWERS.jsonl has one line per traffic-train request, {"answers": <System One answers to the rule's
questions>}. It writes rule-auto-low.json and rule-auto-high.json beside RULE.json and prints the cutoffs;
commit both files before the auto runs. Only scores and thresholds leave the input; no request text.
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "proxy"))
from decide import rule_score  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rule")
    ap.add_argument("answers")
    ap.add_argument("--low", type=float, default=0.3, help="target Opus share for auto-low")
    ap.add_argument("--high", type=float, default=0.5, help="target Opus share for auto-high")
    a = ap.parse_args()
    rule = json.loads(Path(a.rule).read_text())
    scores = sorted((rule_score(json.loads(line)["answers"], rule) for line in open(a.answers)), reverse=True)
    for name, share in (("auto-low", a.low), ("auto-high", a.high)):
        cut = scores[max(round(share * len(scores)) - 1, 0)]  # the k-th highest score: k = share x n go strong
        out = Path(a.rule).with_name(f"rule-{name}.json")
        out.write_text(json.dumps({**rule, "threshold": cut, "target_share": share, "train_n": len(scores),
                                   "train_share": sum(s >= cut for s in scores) / len(scores)}, indent=1))
        print(f"{name}: threshold={cut:.6f} target={share} realized_on_train={sum(s >= cut for s in scores) / len(scores):.3f} -> {out}")


if __name__ == "__main__":
    main()
