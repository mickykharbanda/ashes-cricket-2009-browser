import sys, collections
sys.path.insert(0, "tools")
from trace_splice import trace
sites = [l.split() for l in open("build/splice-sites.txt")]
exits = collections.Counter(); jcc = 0; lens = []
mn = collections.Counter()
rows = []
for site, kind, target in sites:
    out, ex = trace(int(target, 16), 2000)
    exits[ex[0].split()[0]] += 1
    lens.append(len(out))
    j = [t for _, t, _ in out if t.split()[0].startswith("j") and t.split()[0] != "jmp"]
    jcc += bool(j)
    for _, t, _ in out: mn[t.split()[0]] += 1
    rows.append("%s %s %s steps=%d exit=%s %x jcc=%d" % (site, kind, target, len(out), ex[0], ex[1], len(j)))
open("build/splice-survey.txt", "w").write("\n".join(rows) + "\n")
print(exits, "with jcc:", jcc, "max steps", max(lens), "median", sorted(lens)[len(lens)//2])
print(mn.most_common(40))
