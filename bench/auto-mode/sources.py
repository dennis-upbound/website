# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""The post follows its sources (sources.yaml): each section maps to the files it is written from, the YAML
blocks are copies of the blocks in those files, and every number traces to a line in a source.

uv run sources.py            # check, as verify.py does
uv run sources.py --write    # copy the verbatim blocks from their sources into the post

Sources prefixed proto: live in the auto-router prototype (AUTO_PROTOTYPE_DIR, default
~/work/modelplane-auto-router-prototype); bench: is this folder. Without the prototype, the checks that read
it are skipped with a note and the rest still run.
"""
import os, pathlib, re, sys

import yaml

HERE = pathlib.Path(__file__).resolve().parent
POST = HERE.parent.parent / "content/blog/2026-12-07-auto-mode-on-modelplane/index.mdx"
PROTO = pathlib.Path(os.environ.get("AUTO_PROTOTYPE_DIR", "~/work/modelplane-auto-router-prototype")).expanduser()
S = yaml.safe_load((HERE / "sources.yaml").read_text())
FILLED = S["filled_slots"]  # fill.py writes these from results/, so their numbers trace through it
flat = lambda s: " ".join(s.split())


def path(ref):
    kind, rel = ref.split(":", 1)
    return {"proto": PROTO, "bench": HERE}[kind] / rel


def readable(ref):
    return not ref.startswith("url:") and (ref.startswith("bench:") or PROTO.exists())


def block(text, first):
    """The body of the fenced block whose first line is `first`."""
    for body in re.findall(r"```\w*\n(.*?)```", text, re.S):
        if body.split("\n", 1)[0].strip() == first:
            return body
    return None


def write():
    t = POST.read_text()
    for b in S["blocks"]:
        src = block(path(b["source"]).read_text(), b["first_line"])
        old = block(t, b["first_line"])
        if src is None or old is None:
            sys.exit(f"block {b['first_line']!r} missing from {'the source' if src is None else 'the post'}")
        t = t.replace(old, src, 1)
    POST.write_text(t)


def prose(post):
    """The post as the numbers check reads it: no frontmatter, filled slots, comments, code, link targets or
    issue numbers, and with whitespace flattened."""
    t = re.sub(r"^---\n.*?\n---\n", "", post, flags=re.S)
    for name in FILLED:
        t = re.sub(r"\{/\* AUTO:%s \*/\}.*?\{/\* /AUTO:%s \*/\}" % (name, name), "", t, flags=re.S)
    t = re.sub(r"\{/\*.*?\*/\}", "", t, flags=re.S)
    t = re.sub(r"```.*?```", "", t, flags=re.S)
    t = re.sub(r"`[^`]*`", "", t)
    t = re.sub(r"\]\([^)]*\)", "]", t)
    t = re.sub(r"#\d+", "", t)
    t = re.sub(r"^\s*\d+\. ", "", t, flags=re.M)  # list markers
    return flat(t)


def numbers(text):
    """Numbers left in text, skipping names that hold digits (gpt-5, Qwen3-0.6B, 26B, p90)."""
    text = re.sub(r"[\w.-]*[A-Za-z][\w.-]*\d[\w.]*|\b\d[\w.]*[A-Za-z][\w.-]*", " ", text)
    return re.findall(r"(?<![\w.])[−-]?\$?\d[\d,]*(?:\.\d+)?[%×]?", text)


def run(check, notes):
    post = POST.read_text()
    if not PROTO.exists():
        notes.append(f"sources: prototype not found at {PROTO}; set AUTO_PROTOTYPE_DIR to check the proto: sources")
    heads = re.findall(r"^#{2,3} (.+)$", post, re.M)
    mapped = [s["post"] for s in S["sections"]]
    check(sorted(heads) == sorted(h for h in mapped if h != "intro"),
          f"sources.yaml maps every post heading ({len(heads)}) and no other")
    for s in S["sections"]:
        for src in s["sources"]:
            if not readable(src["file"]):
                continue
            f = path(src["file"])
            ok = f.exists() and ("section" not in src or re.search(r"^#+ %s\s*$" % re.escape(src["section"]),
                                                                   f.read_text(), re.M))
            check(bool(ok), f"source for {s['post']!r}: {src['file']}" + (f" § {src['section']}" if "section" in src else ""))
    for b in S["blocks"]:
        mine = block(post, b["first_line"])
        if readable(b["source"]):
            theirs = block(path(b["source"]).read_text(), b["first_line"])
            check(mine is not None and mine == theirs, f"block {b['first_line']!r} is the one in {b['source']}")
        else:
            check(mine is not None, f"block {b['first_line']!r} is in the post")
    text = prose(post)
    for t in S["names"] + S["numbers"]:
        lit = flat(t["post"])
        check(lit in text, f"traced text in the post: {lit!r}")
        if readable(t["source"]):
            src = flat(path(t["source"]).read_text())
            check(all(flat(x) in src for x in ([t["find"]] if isinstance(t["find"], str) else t["find"])),
                  f"{lit!r} traces to {t['source']}: {t['find']!r}")
        text = text.replace(lit, " ")
    left = numbers(text)
    check(not left, "every number in the post traces to a source in sources.yaml"
          + (f"; untraced: {', '.join(left[:12])}" if left else ""))


if __name__ == "__main__":
    if "--write" in sys.argv:
        write()
    fails, notes = [], []

    def check(ok, what):
        print(("ok    " if ok else "FAIL  ") + what)
        if not ok:
            fails.append(what)

    run(check, notes)
    for n in notes:
        print("note  " + n)
    sys.exit(1 if fails else 0)
