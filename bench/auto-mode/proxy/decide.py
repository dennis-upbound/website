"""What a router sees and how a decision model is asked: one copy, shared by the bench and the proxy.

router_input: the request with harness <system-reminder> blocks removed, cut to the first 2,000 and
last 6,000 tokens (tiktoken cl100k as the counter). systemone_body: a System One request with the
request as a JSON object state, carrying the decision-function instruction.
"""
import re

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
