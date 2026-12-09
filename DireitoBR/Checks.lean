import DireitoBR.Model

/-!
# Drafting checks over the corpus

Each check is a plain function from the corpus to findings, the same definitions the certificates in `Certs/`
restate for the kernel (after triage).

* **dangling-ref**: an in-force provision cites, in words, a provision that exists nowhere: not in the repository
  text and, for a whole article, not on the act's Planalto page either.
* **ref-to-inactive**: it cites a provision that is revoked, vetoed or suppressed.
* **ref-not-in-repo**: it cites an article the Planalto page has and the repository text lacks (effects that start
  later, such as LC 214/2025 arts. 168-171, or a repository gap). Kept apart: usually intended.
* **ref-to-repealed-act**: it cites an article of an act repealed as a whole (kept apart: a forwarding rule
  usually redirects such references, as CPC 2015 art. 1.046 § 4º and Código Civil art. 2.046 do).
* **duplicate-designation**: two provisions with the same designation under the same parent.
* **unbalanced-parentheses**: a provision's own words open a parenthesis they never close, or close one never opened.
-/

namespace DireitoBR

structure Finding where
  cls : String
  citing : String
  target : String
  detail : String
  deriving Repr, Inhabited

/-- The deepest ancestor of an identifier that exists. -/
def nearestExisting (c : Code) (id : String) : String := Id.run do
  let mut parts := (id.splitOn "/").toArray
  while parts.size > 1 do
    let cand := "/".intercalate parts.toList
    if c.byId.contains cand then return cand
    parts := parts.pop
  return ""

def checkRefs (c : Code) : Array Finding := Id.run do
  let mut out := #[]
  for p in c.provs do
    if !c.inForce p.id then continue
    for w in p.rel do
      let readings := #[w.target] ++ w.alts
      let sts := readings.map c.statusOf
      if sts.contains (some "in-force") then continue
      if c.actSize.get? ((w.target.splitOn "/").headD "") == some 0 then
        -- the whole act is repealed and its references are forwarded (CPC 2015 art. 1.046 § 4º, CC art. 2.046)
        out := out.push ⟨"ref-to-repealed-act", p.id, w.target, w.phrase⟩
        continue
      if sts.contains (some "not-in-repo") then
        out := out.push ⟨"ref-not-in-repo", p.id, w.target, w.phrase⟩
      else if sts.contains (some "inactive") then
        out := out.push ⟨"ref-to-inactive", p.id, w.target, w.phrase⟩
      else
        out := out.push ⟨"dangling-ref", p.id, w.target, s!"{w.phrase} — nearest existing: {nearestExisting c w.target}"⟩
  return out

def checkDuplicates (c : Code) : Array Finding := Id.run do
  let mut seen : Std.HashMap String Nat := {}
  let mut out := #[]
  for p in c.provs do
    let n := seen.getD p.id 0
    if n == 1 && p.status == "in-force" then
      out := out.push ⟨"duplicate-designation", p.id, p.id, s!"{p.file}:{p.line}"⟩
    seen := seen.insert p.id (n + 1)
  return out

/-- Parentheses in a provision's own words, skipping text inside curly quotation marks: (final depth, lowest depth). -/
def parenDepth (s : String) : Int × Int :=
  let (d, low, _) := s.foldl (fun (d, low, q) ch =>
    if ch == '“' then (d, low, q + 1) else if ch == '”' then (d, low, q - 1)
    else if q > 0 then (d, low, q)
    else if ch == '(' then (d + 1, low, q) else if ch == ')' then (d - 1, min low (d - 1), q) else (d, low, q))
    ((0 : Int), (0 : Int), (0 : Int))
  (d, low)

def checkParens (c : Code) : Array Finding := Id.run do
  let mut out := #[]
  for p in c.provs do
    if !c.inForce p.id || p.text.isEmpty then continue
    let (d, low) := parenDepth p.text
    if d != 0 || low < 0 then
      out := out.push ⟨"unbalanced-parentheses", p.id, p.id, s!"depth {d}, lowest {low}"⟩
  return out

def runAll (c : Code) : Array Finding := checkRefs c ++ checkDuplicates c ++ checkParens c

end DireitoBR
