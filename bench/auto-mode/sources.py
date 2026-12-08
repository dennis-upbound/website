# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Each auto mode post follows its sources (sources.yaml for the first post, sources-routers.yaml for the
second; each names its post): each section maps to the files it is written from, the YAML
blocks are copies (or, marked subset, line-for-line excerpts) of the blocks in those files, every number traces
to a line in a source, and every source section is either used or listed as left out on purpose. The post's
diagrams are its own abstract versions (3 to 6 boxes) of the source's, rendered from diagrams/.

uv run sources.py            # check, as verify.py does
uv run sources.py --write    # copy the verbatim blocks and tables into the post and render the diagrams

Sources prefixed proto: live in the auto-router prototype (AUTO_PROTOTYPE_DIR, default
~/work/modelplane-auto-router-prototype), read at the commit sources.yaml pins (proto_rev); bench: is this
folder. Without the prototype, the checks that read
it are skipped with a note and the rest still run.
"""
import os, pathlib, re, sys

import yaml

HERE = pathlib.Path(__file__).resolve().parent
PROTO = pathlib.Path(os.environ.get("AUTO_PROTOTYPE_DIR", "~/work/modelplane-auto-router-prototype")).expanduser()
YAMLS = [HERE / "sources.yaml", HERE / "sources-routers.yaml"]  # one per post
S, POST, FILLED = {}, None, []


def use(f):
    """Point the checks at one post's sources file."""
    global S, POST, FILLED
    S = yaml.safe_load(f.read_text())
    for k in ("filled_slots", "sections", "blocks", "tables", "diagrams", "covered", "omitted", "names", "numbers"):
        S.setdefault(k, [])
    POST = HERE.parent.parent / S["post"]
    FILLED = S["filled_slots"]  # fill.py writes these from results/, so their numbers trace through it
flat = lambda s: " ".join(s.split())


def path(ref):
    kind, rel = ref.split(":", 1)
    return {"proto": PROTO, "bench": HERE}[kind] / rel


def read(ref):
    """A source's text: proto: files at the prototype commit sources.yaml pins (proto_rev), so a post update
    is a reviewed bump of that commit; bench: files as they are."""
    kind, rel = ref.split(":", 1)
    if kind == "proto" and S.get("proto_rev"):
        import subprocess
        r = subprocess.run(["git", "-C", str(PROTO), "show", f"{S['proto_rev']}:{rel}"], capture_output=True, text=True)
        if r.returncode:
            raise FileNotFoundError(f"{rel} at {S['proto_rev']}")
        return r.stdout
    return path(ref).read_text()


def exists(ref):
    try:
        read(ref)
        return True
    except (FileNotFoundError, IsADirectoryError):
        return False


def readable(ref):
    return not ref.startswith("url:") and (ref.startswith("bench:") or PROTO.exists())


def block(text, first):
    """The body of the fenced block whose first line is `first`."""
    for body in re.findall(r"```\w*\n(.*?)```", text, re.S):
        if body.split("\n", 1)[0].strip() == first:
            return body
    return None


def table(text, header):
    """The markdown table whose header row is `header`, as its lines."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.strip() == header:
            j = i
            while j < len(lines) and lines[j].startswith("|"):
                j += 1
            return "\n".join(lines[i:j])
    return None


def mermaid(d):
    """The n-th mermaid block of a source file."""
    blocks = re.findall(r"```mermaid\n(.*?)```", read(d["source"]), re.S)
    return blocks[d["index"]] if d["index"] < len(blocks) else None


DIAGRAMS = HERE / "diagrams"
ASSETS = HERE.parent.parent / "public/blog/auto-mode-on-modelplane"  # both posts' images


def write():
    import subprocess
    t = POST.read_text()
    for b in S["blocks"]:
        if b.get("subset"):
            continue
        src = block(read(b["source"]), b["first_line"])
        old = block(t, b["first_line"])
        if src is None or old is None:
            sys.exit(f"block {b['first_line']!r} missing from {'the source' if src is None else 'the post'}")
        t = t.replace(old, src, 1)
    for b in S["tables"]:
        src, old = table(read(b["source"]), b["header"]), table(t, b["header"])
        if src is None or old is None:
            sys.exit(f"table {b['header']!r} missing from {'the source' if src is None else 'the post'}")
        t = t.replace(old, src, 1)
    POST.write_text(t)
    for d in S["diagrams"]:  # the post's own abstract diagrams, rendered in the site's colours
        subprocess.run(["mmdc", "-q", "-i", str(DIAGRAMS / f"{d['out']}.mmd"), "-o", str(ASSETS / f"{d['out']}.svg"),
                        "-c", str(DIAGRAMS / "mermaid.json"), "-b", "#001D2F"], check=True)


def prose(post):
    """The post as the numbers check reads it: no frontmatter, filled slots, comments, code, link targets or
    issue numbers or copied tables, and with whitespace flattened."""
    t = re.sub(r"^---\n.*?\n---\n", "", post, flags=re.S)
    for name in FILLED:
        t = re.sub(r"\{/\* AUTO:%s \*/\}.*?\{/\* /AUTO:%s \*/\}" % (name, name), "", t, flags=re.S)
    for b in S["tables"]:  # copied from their source, so traced as a whole
        tb = table(t, b["header"])
        t = t.replace(tb, "") if tb else t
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
    for f in YAMLS:
        use(f)
        run_one(lambda ok, what: check(ok, f"{S['post'].split('/')[2]}: {what}"), notes)


def run_one(check, notes):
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
            ok = exists(src["file"]) and ("section" not in src or re.search(
                r"^#+ %s\s*$" % re.escape(src["section"]), read(src["file"]), re.M))
            check(bool(ok), f"source for {s['post']!r}: {src['file']}" + (f" § {src['section']}" if "section" in src else ""))
    for b in S["blocks"]:
        mine = block(post, b["first_line"])
        if readable(b["source"]):
            theirs = block(read(b["source"]), b["first_line"])
            if b.get("subset"):
                ok = mine is not None and theirs is not None and set(mine.splitlines()) <= set(theirs.splitlines())
                check(ok, f"block {b['first_line']!r} is an excerpt of the one in {b['source']}")
            else:
                check(mine is not None and mine == theirs, f"block {b['first_line']!r} is the one in {b['source']}")
        else:
            check(mine is not None, f"block {b['first_line']!r} is in the post")
    for b in S["tables"]:
        mine = table(post, b["header"])
        if readable(b["source"]):
            check(mine is not None and mine == table(read(b["source"]), b["header"]),
                  f"table {b['header']!r} is the one in {b['source']}")
        else:
            check(mine is not None, f"table {b['header']!r} is in the post")
    for d in S["diagrams"]:
        kept = DIAGRAMS / f"{d['out']}.mmd"
        boxes = set(re.findall(r"\b([A-Za-z]\w*)\s*[\[({]", kept.read_text())) if kept.exists() else set()
        check(kept.exists() and (ASSETS / f"{d['out']}.svg").exists() and f"/{d['out']}.svg)" in post
              and 3 <= len(boxes) <= 6,
              f"diagram {d['out']}: source in diagrams/, rendered SVG, in the post, {len(boxes)} boxes (3 to 6)")
        if readable(d["abstracts"]["source"]):
            check(mermaid(d["abstracts"]) is not None,
                  f"diagram {d['out']} abstracts mermaid block {d['abstracts']['index']} of {d['abstracts']['source']}")
    for doc in S["covered"]:  # every section of the design doc is used by the post or left out on purpose
        if readable(doc):
            used = {x["section"] for s in S["sections"] for x in s["sources"] if x["file"] == doc and "section" in x}
            heads = re.findall(r"^#{2,3} (.+?)\s*$", read(doc), re.M)
            stray = [h for h in heads if h not in used and h not in S["omitted"]]
            check(not stray, f"every section of {doc} is used or omitted on purpose"
                  + (f"; neither: {', '.join(stray)}" if stray else ""))
    text = prose(post)
    for t in S["names"] + S["numbers"]:
        lit = flat(t["post"])
        check(lit in text, f"traced text in the post: {lit!r}")
        if readable(t["source"]):
            src = flat(read(t["source"]))
            check(all(flat(x) in src for x in ([t["find"]] if isinstance(t["find"], str) else t["find"])),
                  f"{lit!r} traces to {t['source']}: {t['find']!r}")
        text = text.replace(lit, " ")
    left = numbers(text)
    check(not left, "every number in the post traces to a source in sources.yaml"
          + (f"; untraced: {', '.join(left[:12])}" if left else ""))


if __name__ == "__main__":
    if "--write" in sys.argv:
        for f in YAMLS:
            use(f)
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
