# public.json, the input to plots.py and fill.py

One file per slice (`public`, `champagne`). `fill.py --bench DIR` writes it from the bench's `cv.json`
(nested cross-validation, the ranking) and `results.json` (the test split, secondary). Every interval is
a 90% interval; for the preregistered rows the CPT(80%) interval and the paired differences come from
the refit bootstrap (fit on in-bag items, scored out of bag).

    {
      "slice": "public",                      # or "champagne"
      "meta": {"cheap": "Qwen2.5-Coder-7B-Instruct", "strong": "gpt-5-chat",
               "n": 2348, "n_test": 469,      # all items (cross-validation); the test split
               "interval": 0.9, "exploratory": true, "method": "...",
               "random_cpt80": {"est": 0.80, "lo": 0.77, "hi": 0.83},
               "illustrative": false},
      "routers": [
        {"id": "karpo-4b/nine",                # unique
         "label": "karpo-decision 4B",         # shown in charts and tables
         "family": "decision",                 # decision | nemotron | sr | sr-d3 | cpu | large | reference
         "headline": true,                     # draw on the curve chart
         "cpt80": {"est": 0.63, "lo": 0.61, "hi": 0.68},   # PRIMARY: cost share of always-strong at 80% of the gap; null if never reached
         "vs_sr": {"est": 0.0, "lo": -0.07, "hi": 0.05, "holm_p": 1.0},      # paired CPT(80%) difference, cost share (negative = cheaper)
         "vs_random": {"est": -0.17, "lo": -0.21, "hi": -0.11, "holm_p": 0.0},
         "at_threshold": {"saving": {"est": 0.36, "lo": 0.34, "hi": 0.38},  # saving vs always-strong at the threshold chosen on validation
                          "gap": {"est": 0.81, "lo": 0.79, "hi": 0.83}},    # and the quality gap it recovers there
         "roc_auc": 0.66,                      # ROC AUC of the gain head (cheap fails and strong succeeds)
         "cost_curve_area": 0.63,              # area under quality-against-cost, cost and quality both 0-1; random 0.5
         "test_cpt80": {"est": 0.68, "lo": 0.64, "hi": 0.73},              # the same on the test split, secondary
         "latency_ms": {"p50": 240, "p95": 410},  # time the router adds per routed request; null until timed
         "curve": [[0.0, 0.0], [0.1, 0.32], ...]}  # [cost share, gap recovered], cost ascending
      ]
    }

Cost is a share of always-strong cost (always-cheap sits at its own cost, near 0). Quality is the
performance gap recovered: 0 at always-cheap, 1 at always-strong; the oracle can exceed 1.

With `--bench`, public.json also carries `nines`: the bench's `nines.json` as written (per pair: `rows`
keyed by router id, each with `targets` "0.1" / "0.05" / "0.01" / "0.001" holding `saving`,
`regression`, `net`, their `*_ci90`, and `status`: ok, unresolved, not reached or not resolvable).
fill.py builds the post's results table, the nines ladder and the benchmark sentence from it, and
nines_charts.py draws pareto and saving-by-nines from the same file.
