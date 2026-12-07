# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml", "tiktoken"]
# ///
"""Ask decision models the post's questions about each example request; print a markdown table.

uv run examples.py NAME=URL [NAME=URL ...]   (URL: a decision model's /v1/systemone)
"""
import json, pathlib, sys, urllib.request
import yaml

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "proxy"))
from decide import DIRECT, router_input, systemone_body  # the same input rule and request as the proxy

QUESTIONS = yaml.safe_load((HERE.parent / "questions.yaml").read_text())["questions"]

def ask(url: str, request: str) -> dict:
    qs = {k: {"type": "noul", "instructions": v} for k, v in QUESTIONS.items()} | {"direct": DIRECT}
    try:  # vLLM lists its model; karpo's server takes any name
        model = json.load(urllib.request.urlopen(url.replace("/v1/systemone", "/v1/models"), timeout=10))["data"][0]["id"]
    except Exception:
        model = "decision"
    body = systemone_body(model, router_input(request), qs)
    r = urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=120)
    a = json.load(r)["answers"]
    return {k: (a[k]["noul"] if k != "direct" else a[k]["probabilities"]["frontier"]) for k in qs}

def main() -> None:
    targets = dict(arg.split("=", 1) for arg in sys.argv[1:])
    examples = yaml.safe_load((HERE / "examples.yaml").read_text())
    out = {name: {e["id"]: ask(url, e["request"]) for e in examples} for name, url in targets.items()}
    (HERE / "answers.json").write_text(json.dumps(out, indent=1))
    keys = list(QUESTIONS) + ["direct"]
    for name, rows in out.items():
        print(f"\n### {name}\n\n| Example | " + " | ".join(f"`{k}`" for k in keys) + " |")
        print("|---" * (len(keys) + 1) + "|")
        for i, row in rows.items():
            print(f"| {i} | " + " | ".join(f"{row[k]:.2f}" for k in keys) + " |")

if __name__ == "__main__":
    main()
