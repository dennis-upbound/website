# results.json, the input to plots.py and fill.py

One file per slice (`public`, `champagne`). The bench writes it; an adapter is fine if its own
summary differs.

    {
      "slice": "public",                      # or "champagne"
      "meta": {"cheap": "MiMo-V2.6-Flash", "strong": "Claude Opus", "n_test": 2140,
               "pipeline_hash": "abc1234", "illustrative": false},
      "routers": [
        {"id": "karpo-4b-questions",          # unique
         "label": "Decision model, karpo 4B",  # shown in charts and tables
         "family": "decision",                 # decision | nemotron | sr | sr-d3 | cpu | large | reference
         "model": "karpo-decision-4b", "params_b": 4.5,   # decision/nemotron only
         "regime": "questions",                # questions | direct | pair | score | category | all
         "headline": true,                     # draw on the curve chart
         "cpt80": {"est": 0.41, "lo": 0.37, "hi": 0.45},  # cost as a fraction of always-strong; null if never reached
         "cpt50": {"est": 0.22, "lo": 0.19, "hi": 0.25},
         "auc": 0.71,
         "latency_ms": {"p50": 240, "p95": 410},  # time the router adds per routed request, from the timing stage; null if none
         "curve": [[0.0, 0.0], [0.1, 0.32], ...]}  # [cost fraction, gap recovered], cost ascending
      ]
    }

Cost is a fraction of always-strong cost (always-cheap sits at its own cost, near 0). Quality is
performance gap recovered: 0 at always-cheap, 1 at always-strong; the oracle can exceed 1.
