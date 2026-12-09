import Lean.Data.Json
import DireitoBR.Checks

open DireitoBR Lean

/-- `lake exe brcheck data/corpus.tsv data/findings.json` -/
def main (args : List String) : IO UInt32 := do
  let (inp, outp) := match args with
    | [a, b] => (a, b)
    | _ => ("data/corpus.tsv", "data/findings.json")
  let c ← load inp
  let fs := runAll c
  let js := fs.map fun f => Json.mkObj [("cls", f.cls), ("citing", f.citing), ("target", f.target), ("detail", f.detail)]
  IO.FS.writeFile outp (Json.arr js).pretty
  let classes := fs.foldl (fun (m : Std.HashMap String Nat) f => m.insert f.cls (m.getD f.cls 0 + 1)) {}
  IO.println s!"{c.release}: {c.provs.size} provisions, {fs.size} findings"
  for (k, v) in classes.toList do IO.println s!"  {k}: {v}"
  return 0
