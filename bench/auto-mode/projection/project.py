# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Projected savings and latency of auto mode on our own Claude Code workload. `make projection` runs it.

Reads only data/ (each file names its source, date and units) and writes ../results/projection.json.
Main stays on Opus; a share of subagent conversations goes to the cheap model. Three tiers, kept apart:

  measured, benchmark            the routing share at the benchmark's operating point (routing.json)
  measured, MiMo on RTX PRO 6000 MiMo as we serve it today (2 GPUs shared with users): measured speeds
  projected, MiMo on B300        a published Blackwell decode speed; cost bounded above by GLM sizing

Cost saved is a share of the workload's total spend with every request on Opus. Latency change is per
subagent conversation, requests in sequence: each request takes its time to first byte plus its output
tokens over the decode speed, and the router's decision call is added once. Low/mid/high follow the
routing share's interval; the B300 cost bound's high price goes with the low and mid shares.
"""
import json
from pathlib import Path
from statistics import median

HERE = Path(__file__).parent
DATA = HERE / "data"
OUT = HERE.parent / "results" / "projection.json"
KINDS = ("input", "cache_read", "cache_write", "output")


def load(name):
    return json.loads((DATA / name).read_text())


def cost(share: dict, price: dict) -> float:
    """Dollars per million tokens of the whole workload for one class at per-kind prices."""
    return sum(share[k] * price[k] for k in KINDS)


def main():
    w, prices, speeds, routing = load("workload.json"), load("prices.json"), load("speeds.json"), load("routing.json")
    dec = [json.loads(l)["seconds"] for l in (DATA / "decision_overhead.jsonl").read_text().splitlines() if l]
    main_s, sub_s = w["token_share"]["main"], w["token_share"]["subagent"]
    shares = routing["cheap_share_low_mid_high"]
    opus = prices["opus"]
    base = cost(main_s, opus) + cost(sub_s, opus)
    sub_opus = cost(sub_s, opus)

    def saved(sub_cheap):  # one cheap-side cost per share
        return [round(s * (sub_opus - c) / base, 4) for s, c in zip(shares, sub_cheap)]

    out_per_req, reqs = w["subagent_output_tokens_per_request"], w["subagent_requests_per_conversation"]
    t_req = lambda sp: sp["ttft_s"] + out_per_req / sp["tok_s"]
    opus_conv = reqs * t_req(speeds["opus_measured"])
    d = median(dec)

    def latency(sp):
        return [round((s * reqs * (t_req(sp) - t_req(speeds["opus_measured"])) + d) / opus_conv, 4) for s in shares]

    b300, gpu = prices["mimo_b300_bound"], prices["mimo_rtx_pro_6000_gpu"]
    sub_tokens = sum(sub_s[k] for k in KINDS)
    b300_cost = [sub_tokens * b300[k] for k in ("per_token_high", "per_token_high", "per_token_low")]
    out = {
        "label": "PROJECTION on our workload, except where a tier says measured. Inputs: data/*.json, each with its source.",
        "tiers": {
            "measured, benchmark": {
                "cheap_share_low_mid_high": shares, "source": routing["source"]},
            "measured, MiMo on RTX PRO 6000": {
                "cost_saved_low_mid_high": saved([cost(sub_s, gpu["price_cached_at_0"])] * 3),
                "cost_label": "our GPU cost at the observed utilisation, cache reads at 0 (primary), on demand",
                "cost_saved_low_mid_high_flat_all_tokens": saved([sub_tokens * gpu["per_token"]["all_tokens_flat"]] * 3),
                "cost_saved_low_mid_high_full_load": gpu["full_load_note"] if gpu["per_token"]["full_load"] is None
                    else saved([cost(sub_s, {**gpu["price_cached_at_0"], **dict.fromkeys(("input", "cache_write", "output"), gpu["per_token"]["full_load"])})] * 3),
                "cost_saved_low_mid_high_list_price": saved([cost(sub_s, prices["mimo_rtx_pro_6000_list"])] * 3),
                "list_price_label": prices["mimo_rtx_pro_6000_list"]["label"],
                "gpu_cost": gpu,
                "subagent_latency_change_low_mid_high": latency(speeds["mimo_rtx_pro_6000_measured"]),
                "speed": speeds["mimo_rtx_pro_6000_measured"]},
            "projected, MiMo on B300": {
                "cost_saved_low_mid_high": saved(b300_cost), "cost_label": b300["label"],
                "subagent_latency_change_low_mid_high": latency(speeds["mimo_b300_published"]),
                "speed": speeds["mimo_b300_published"],
                "latency_note": "holds only at the published run's load (concurrency 64)"},
        },
        "inputs": {"workload": w, "opus_price": opus, "opus_speed": speeds["opus_measured"],
                   "decision_s_median": d, "decision_calls": len(dec),
                   "subagent_seconds_per_conversation_on_opus": round(opus_conv, 1)},
        "units": "cost saved: share of total spend with every request on Opus; latency change: share of a subagent "
                 "conversation's time on Opus (negative is faster)",
    }
    OUT.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    p = lambda v: "/".join(f"{100 * x:+.1f}%" for x in v)
    t = out["tiers"]
    print(f"measured, MiMo on RTX PRO 6000: cost saved {p(t['measured, MiMo on RTX PRO 6000']['cost_saved_low_mid_high'])}, "
          f"subagent latency {p(t['measured, MiMo on RTX PRO 6000']['subagent_latency_change_low_mid_high'])}")
    print(f"projected, MiMo on B300: cost saved {p(t['projected, MiMo on B300']['cost_saved_low_mid_high'])}, "
          f"subagent latency {p(t['projected, MiMo on B300']['subagent_latency_change_low_mid_high'])}")


if __name__ == "__main__":
    main()
