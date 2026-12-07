# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Send the smoke-test requests through auto routers with `model: auto`, print each routing decision
as it happens, then a summary per decision model. Writes smoke.json next to this file.

uv run smoke.py "OTel 26B=http://127.0.0.1:8787" "karpo 4B=http://127.0.0.1:8788"
"""
import json, pathlib, statistics, sys, time, urllib.request
import yaml

HERE = pathlib.Path(__file__).parent
LABELS = {"arithmetic": "What is 17 times 23?", "rename": "Rename a variable in a two-line script",
          "summary": "Summarize a paragraph in one sentence", "regex": "Write a regex for US ZIP codes",
          "failing-test": "Find and fix an intermittent nil pointer", "refactor": "Move duplicated retry logic into one package",
          "proof": "Prove every finite integral domain is a field", "vague": '"Make the dashboard better."',
          "design": "Plan a zero-downtime GPU migration", "sql": "SQL for each region's top 3 customers"}
B, D, G, M, R = "\033[1m", "\033[2m", "\033[32m", "\033[35m", "\033[0m"

def route(url: str, text: str, run: str) -> dict:
    body = {"model": "auto", "max_tokens": 1, "system": f"smoke {run}", "messages": [{"role": "user", "content": text}]}
    req = urllib.request.Request(url + "/v1/messages", json.dumps(body).encode(),
                                 {"content-type": "application/json", "anthropic-version": "2023-06-01"})
    with urllib.request.urlopen(req, timeout=120) as r:
        r.read()
        h = r.headers
    return {"model": h["x-auto-model"], "p": float(h["x-auto-p-frontier"]), "ms": int(h["x-auto-decision-ms"])}

def main() -> None:
    examples = yaml.safe_load((HERE / "examples.yaml").read_text())
    run, out = str(time.time()), {}
    for name, url in (a.split("=", 1) for a in sys.argv[1:]):
        print(f"\n{B}{name}{R} {D}decides, model: auto{R}")
        rows = []
        for e in examples:
            r = route(url, e["request"], run) | {"id": e["id"]}
            rows.append(r)
            c = M if r["model"].endswith("opus") else G
            print(f"  {LABELS[e['id']]:<46} {c}→ {r['model']:<13}{R} {D}P(frontier) {r['p']:.2f}  {r['ms']:>4}ms{R}", flush=True)
        out[name] = rows
    (HERE / "smoke.json").write_text(json.dumps(out, indent=1))
    print(f"\n{B}{'decision model':<16}{'to Opus':>9}{'median decision':>18}{R}")
    for name, rows in out.items():
        share = sum(r["model"].endswith("opus") for r in rows) / len(rows)
        print(f"{name:<16}{share:>9.0%}{statistics.median(r['ms'] for r in rows):>16.0f}ms")

if __name__ == "__main__":
    main()
