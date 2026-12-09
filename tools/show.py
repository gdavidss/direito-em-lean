"""Print findings with the citing words around each reference.
    python3 -I tools/show.py [--sample N] [class ...]"""
import json, random, sys
args = sys.argv[1:]
n = None
if args[:1] == ["--sample"]:
    n = int(args[1]); args = args[2:]
F = json.load(open("data/findings.json"))
text = {}
for line in open("data/corpus.tsv", encoding="utf-8"):
    if line.startswith("P\t"):
        f = line.rstrip("\n").split("\t")
        text.setdefault(f[1], f[8])
idx = [i for i, f in enumerate(F) if not args or f["cls"] in args]
if n:
    random.seed(7); idx = sorted(random.sample(idx, min(n, len(idx))))
for i in idx:
    f = F[i]; t = text.get(f["citing"], ""); ph = f["detail"].split(" — ")[0]; k = max(0, t.find(ph))
    print(f"[{i}] {f['cls']} {f['citing']} -> {f['target']}  ({f['detail'][len(ph):].strip(' —')})\n     …{t[max(0, k-110):k+len(ph)+60]}…")
