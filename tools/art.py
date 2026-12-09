"""Print the repository text of articles by identifier.   python3 -I tools/art.py <brazil-law dir> lc123/art-19 ..."""
import json, sys
from pathlib import Path
D = json.load(open("data/br.json"))
files = {p["id"]: p["file"] for p in D["provisions"] if p["kind"] == "art"}
for a in sys.argv[2:]:
    print(f"===== {a}  ({files.get(a)})")
    if a in files:
        for l in (Path(sys.argv[1]) / files[a]).read_text().splitlines():
            print("   ", l[:230])
