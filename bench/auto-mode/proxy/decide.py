"""What a router sees and how a decision model is asked: one copy, shared by the bench and the proxy.

router_input: the request with harness <system-reminder> blocks removed, cut to the first 2,000 and
last 6,000 tokens (tiktoken cl100k as the counter). systemone_body: a System One request with the
request as a JSON object state, carrying the decision-function instruction. ask: that request as
canonical JSON, so every proxy replica sends the same bytes. strong: the threshold compare, on a fixed grid.
"""
import json
import math
import re
import urllib.request

REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.S)
HEAD, TAIL = 2000, 6000
INST = ("You are a decision function. You will be given a state and one question. "
        "Reply with the answer label only: no words, no punctuation, no explanation.")
DIRECT = {"type": "choice", "instructions": "Which model should answer this request?",
          "criteria": {"small": "a small, fast model that handles routine requests well",
                       "frontier": "a frontier model for hard, multi-step or specialist requests"}}
_enc = None


def router_input(text: str) -> str:
    global _enc
    if _enc is None:
        import tiktoken
        _enc = tiktoken.get_encoding("cl100k_base")
    text = REMINDER.sub("", text)
    t = _enc.encode(text, disallowed_special=())
    return text if len(t) <= HEAD + TAIL else _enc.decode(t[:HEAD]) + "\n…\n" + _enc.decode(t[-TAIL:])


def systemone_body(model: str, text: str, questions: dict) -> dict:
    # The request goes in as a JSON object, beside the instruction. As a bare string, OTel follows the
    # request's own answer format (a letter choice, \boxed{}) and puts almost no mass on the labels.
    return {"model": model, "state": {"request": text}, "instructions": INST, "questions": questions,
            "chat_template_kwargs": {"enable_thinking": False}}


def rule_score(answers: dict, rule: dict | None) -> float:
    """A router's score from System One answers: P(frontier) on DIRECT, or a fitted rule's
    sigmoid(bias + sum w_i (logit P(label_i) - mean_i) / scale_i) over its own question set."""
    if not rule:
        return answers["route"]["probabilities"]["frontier"]
    lg = lambda p: math.log(min(max(p, 1e-6), 1 - 1e-6) / (1 - min(max(p, 1e-6), 1 - 1e-6)))
    z = rule["bias"] + sum(w * (lg(answers[q]["probabilities"][label]) - m) / sd for (q, label), m, sd, w
                           in zip(rule["features"], rule["mean"], rule["scale"], rule["weights"]))
    return 1 / (1 + math.exp(-z))


def ask(url: str, model: str, text: str, questions: dict, timeout: float = 5) -> dict:
    """System One answers. Sorted keys and fixed separators: the same conversation gives the same bytes."""
    data = json.dumps(systemone_body(model, text, questions), sort_keys=True, separators=(",", ":")).encode()
    with urllib.request.urlopen(urllib.request.Request(url, data, {"Content-Type": "application/json"}),
                                timeout=timeout) as r:
        return json.load(r)["answers"]


def strong(p: float, threshold: float) -> bool:
    """p >= threshold on a 1e-6 grid, in integers, so the last bits of math.exp on a platform can't decide."""
    return round(p * 1e6) >= round(threshold * 1e6)
