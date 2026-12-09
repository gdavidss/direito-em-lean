import Std.Data.HashMap

/-!
# Brazilian tax law as data

The Constitution (with the ADCT), the CTN, LC 214/2025 and the federal income, PIS/Cofins and CSLL laws, read from
`data/br.json` (written by `tools/parse_br.py` from lexifina/brazil-law, one file per article, as published by the
Planalto). Each provision keeps its own words, its status, and the references it makes in words
("alínea "b" do inciso I do § 2º deste artigo"), resolved to identifiers such as `lc214/art-138/par-2/inc-I/ali-b`.

`articles` lists every article each act has had on its compiled Planalto page (`tools/planalto_inventory.py`): the
repository drops the file of a revoked article and leaves out provisions whose effects start later.
-/

namespace DireitoBR

open Lean

structure Rel where
  phrase : String
  target : String
  /-- Other readings of the same words (a bare "inciso IV" inside a §: of the caput or of that §). -/
  alts : Array String
  deriving Repr, Inhabited

structure Prov where
  id : String
  kind : String
  parent : Option String
  num : String
  status : String
  text : String
  rel : Array Rel
  file : String
  line : Nat
  deriving Repr, Inhabited

structure Code where
  release : String
  provs : Array Prov
  byId : Std.HashMap String Prov
  /-- Every article on the Planalto pages: `present`, `revoked` or `vetoed`. -/
  articles : Std.HashMap String String
  /-- Number of article files of each act in the repository (0: the act is wholly repealed, e.g. the CPC of 1973). -/
  actSize : Std.HashMap String Nat

/-- In force: the provision and every provision above it are in force. -/
def Code.inForce (c : Code) (id : String) : Bool :=
  let rec go (fuel : Nat) (id : String) : Bool :=
    match fuel, c.byId.get? id with
    | 0, _ => true
    | _, none => false
    | n + 1, some p => p.status == "in-force" && (match p.parent with | some q => go n q | none => true)
  go 12 id

/-- `act/art-N` for any identifier below it. -/
def articleOf (id : String) : String := "/".intercalate ((id.splitOn "/").take 2)

/-- `in-force`, `inactive` (revoked, vetoed or suppressed), `not-in-repo` (the Planalto has the article, the
repository text does not: effects that start later, or a gap in the repository), or `none`: nothing by that name. -/
def Code.statusOf (c : Code) (id : String) : Option String :=
  if c.byId.contains id then some (if c.inForce id then "in-force" else "inactive")
  else if c.byId.contains (articleOf id) then none
  else match c.articles.get? (articleOf id) with
    | some "present" => some "not-in-repo"
    | some _ => some "inactive"      -- revoked or vetoed (Planalto), or enacted and since removed (original text)
    | none => none

/-- Load `data/corpus.tsv` (written by `tools/build_corpus.py`). -/
def load (path : System.FilePath) : IO Code := do
  let mut release := ""
  let mut provs : Array Prov := #[]
  let mut rels : Std.HashMap String (Array Rel) := {}
  let mut articles : Std.HashMap String String := {}
  let mut actSize : Std.HashMap String Nat := {}
  for line in (← IO.FS.lines path) do
    match line.splitOn "\t" with
    | ["M", r] => release := r
    | ["P", id, kind, parent, num, status, file, ln, text] =>
      provs := provs.push ⟨id, kind, if parent.isEmpty then none else some parent, num, status, text, #[], file,
        ln.toNat!⟩
    | ["R", citing, target, alts, phrase] =>
      let a := if alts.isEmpty then #[] else (alts.splitOn "|").toArray
      rels := rels.insert citing ((rels.getD citing #[]).push ⟨phrase, target, a⟩)
    | ["A", id, st] => articles := articles.insert id st
    | ["T", act, _, _, n] => actSize := actSize.insert act n.toNat!
    | _ => pure ()
  provs := provs.map fun p => { p with rel := rels.getD p.id #[] }
  let byId := provs.foldl (fun m p => if m.contains p.id then m else m.insert p.id p) {}
  return ⟨release, provs, byId, articles, actSize⟩

end DireitoBR
