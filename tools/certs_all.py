"""Kernel-checked certificates for every finding reviewed `real` (data/review/verdict_*.json).

    python3 -I tools/certs_all.py <planalto text dir>

Writes Certs/Refs.lean, Certs/Dups.lean, Certs/Parens.lean and data/faults.json (the list the page and README use).

A reference certificate quotes the citing words, then two pieces of evidence and proves a theorem about each:
  * the repository text (lexifina/brazil-law at the pinned commit): every subdivision of the provision the words point
    into, with its status; the cited one is not among those in force;
  * the compiled Planalto page (Internet Archive snapshot, when fetched): the same list as the official page shows it.
A duplicate certificate lists the designations under one parent and proves one occurs twice. A parenthesis
certificate evaluates the count over the provision's words. All proofs are `decide +kernel`.
"""
import glob, json, os, re, sys
from collections import OrderedDict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verify as vf  # noqa: E402

vf.DIR = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/lean-law-ref/planalto-text")
F = json.load(open("data/findings.json"))
V = json.load(open("data/verification.json"))
final = {tuple(x["key"]): x for x in json.load(open("data/review/final.json"))}
idx = json.load(open("data/planalto_index.json")) if os.path.exists("data/planalto_index.json") else {}

text, kind, parent, file_of, title, children, release = {}, {}, {}, {}, {}, {}, ""
for line in open("data/corpus.tsv", encoding="utf-8"):
    f = line.rstrip("\n").split("\t")
    if f[0] == "M":
        release = f[1]
    elif f[0] == "T":
        title[f[1]] = f[3]
    elif f[0] == "P":
        pid = f[1]
        children.setdefault(f[3] or f[1].split("/")[0], []).append((pid.rsplit("/", 1)[-1], f[5]))
        if pid not in text:
            text[pid], kind[pid], parent[pid], file_of[pid] = f[8], f[2], f[3], f"{f[6]}:{f[7]}"


def status(pid):
    cur = pid
    while cur:
        if cur not in text:
            return None
        if not text[cur] or vf.INACT.match(text[cur]):
            return "inactive"
        cur = parent[cur] or None
    return "in-force"


def S(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'


def doc(s):
    return s.replace("-/", "- /").replace("/-", "/ -")


def ns(s):
    return re.sub(r"[^A-Za-z0-9]", "_", s)


def lst(pairs):
    return "[" + ", ".join(f"({S(a)}, {S(b)})" for a, b in pairs) + "]"


HEAD = ["import Certs.Basic", "", "set_option maxRecDepth 200000", "set_option maxHeartbeats 4000000", "", "namespace Certs", ""]
refs, dups, parens, faults, done = [], [], [], [], set()
for i, f in enumerate(F):
    v = final.get((f["cls"], f["citing"], f["target"]))
    if not v or (f["citing"], f["target"]) in done:
        continue
    done.add((f["citing"], f["target"]))
    b, ver = v, V[i]
    c, t = f["citing"], f["target"]
    act = t.split("/")[0]
    snap = idx.get(act if act not in ("adct",) else "cf", {})
    rec = dict(id=i, cls=f["cls"], citing=c, target=t, phrase=b["phrase"], citing_act=title.get(c.split("/")[0], ""),
               target_act=title.get(act, ""), words=text.get(c, ""), kind=ver.get("kind"), broken_by=ver.get("broken_by"),
               tier=b["tier"], reason=v["reason"], file=file_of.get(c), planalto=snap.get("url"), snapshot=snap.get("snapshot"))
    name = ns(c) + "__" + ns(t) + f"_{i}"
    words = re.sub(r"\s+", " ", text.get(c, ""))
    common = [f"namespace {name}", "", f"/-- {doc(v['reason'])}", "",
              f"Source: {release}, `{file_of.get(c)}` (`{c}`); Planalto: {snap.get('url')} (archive {snap.get('snapshot')}).",
              "", f"Citing words: {doc(words)} -/",
              f"def citing : String := {S(c)}", f"def cited : String := {S(t)}", f"def phrase : String := {S(b['phrase'])}",
              f"def text : String := {S(words)}", ""]
    if f["cls"] in ("dangling-ref", "ref-to-inactive", "ref-not-in-repo"):
        parts = t.split("/")
        cont = parts[0]
        for k in range(2, len(parts)):
            cand = "/".join(parts[:k])
            if status(cand) == "in-force":
                cont = cand
            else:
                break
        des = parts[len(cont.split("/"))]
        repo = list(OrderedDict((d, s) for d, s in children.get(cont, []) if not (cont.count("/") == 0 and kind.get(f"{cont}/{d}") != "art")).items())
        if cont.count("/") == 0:
            repo = list(OrderedDict((p.split("/")[1], status(p)) for p in text if p.startswith(cont + "/") and p.count("/") == 1).items())
        if any(d == des and s == "in-force" for d, s in repo):
            continue
        u = vf.units(act if act != "adct" else "adct")
        lines = common + [f"/-- Every subdivision of `{cont}` in the repository text, with its status. -/",
                          f"def repo : List (String × String) := {lst(repo)}",
                          f"/-- `{des}` is not in force under `{cont}` in the repository text. -/",
                          f"theorem not_in_force_repo : ({S(des)}, \"in-force\") ∉ repo := by decide +kernel", ""]
        if u is not None:
            depth = cont.count("/") + 1
            pl = list(OrderedDict((k.split("/")[-1], "in-force" if s[0] in ("in-force", "dup") else "inactive")
                                  for k, s in u.items() if k.startswith(cont + "/") and k.count("/") == depth).items()) \
                if cont.count("/") else list(OrderedDict((k.split("/")[1], "in-force" if s[0] in ("in-force", "dup") else "inactive")
                                                         for k, s in u.items() if k.count("/") == 1).items())
            if any(d == des and s == "in-force" for d, s in pl):
                continue
            lines += [f"/-- Every subdivision of `{cont}` on the compiled Planalto page, with its status. -/",
                      f"def planalto : List (String × String) := {lst(pl)}",
                      f"/-- `{des}` is not in force under `{cont}` on the Planalto page either. -/",
                      f"theorem not_in_force_planalto : ({S(des)}, \"in-force\") ∉ planalto := by decide +kernel", ""]
            rec["evidence"] = "repository + Planalto"
        else:
            rec["evidence"] = "repository"
        refs += lines + [f"end {name}", ""]
    elif f["cls"] == "duplicate-designation":
        par = parent.get(c) or c.split("/")[0]
        des = c.rsplit("/", 1)[-1]
        ds = [d for d, s in children.get(par, [])]
        if ds.count(des) < 2:
            continue
        dups += common + [f"/-- The designations under `{par}`, in order, as the repository text has them. -/",
                          f"def designations : List String := [{', '.join(S(d) for d in ds)}]",
                          f"theorem twice : designations.count {S(des)} ≥ 2 := by decide +kernel", "", f"end {name}", ""]
        rec["evidence"] = "repository + Planalto"
    elif f["cls"] == "unbalanced-parentheses":
        w = re.sub(r"“[^”]*”", "", vf.pb.NOTE2.sub("", vf.pb.NOTE.sub("", text.get(c, ""))))
        chars = "[" + ", ".join("'" + ("\\'" if ch == "'" else "\\\\" if ch == "\\" else ch) + "'" for ch in w) + "]"
        parens += common + [f"def chars : List Char := {chars}",
                            "theorem unbalanced : ¬ Balanced chars := by decide +kernel", "", f"end {name}", ""]
        rec["evidence"] = "repository + Planalto"
    faults.append(rec)

for fname, body in (("Refs", refs), ("Dups", dups), ("Parens", parens)):
    open(f"Certs/{fname}.lean", "w").write("\n".join(HEAD + body + ["end Certs", ""]))
open("Certs/All.lean", "w").write("import Certs.Basic\nimport Certs.References\nimport Certs.Refs\nimport Certs.Dups\nimport Certs.Parens\n")
json.dump(faults, open("data/faults.json", "w"), ensure_ascii=False, indent=1)
print(len(faults), "faults;", sum(1 for x in refs if x.startswith("theorem")), "reference theorems,",
      sum(1 for x in dups if x.startswith("theorem")), "duplicate,", sum(1 for x in parens if x.startswith("theorem")), "parenthesis")
