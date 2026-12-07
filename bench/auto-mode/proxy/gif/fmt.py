import re, sys
t = open(sys.argv[1]).read().replace("**", "")
for k in "AB":
    m = re.search(k + r":\s*(.+)", t)
    if m:
        x = m.group(1).strip().split(". ")[0].rstrip(".") + "."
        print("  " + k + ": " + (x if len(x) <= 96 else x[:93] + "…"))
