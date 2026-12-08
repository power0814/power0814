"""out/shelf2/layout.json (shelf2.py) → 해석기 입력 형식 (stagger.py 와 같은 꼴).

사용법: python3 structure/from_shelf2.py → out/shelf2/analysis_layout.json
        python3 structure/n2.py out/shelf2/analysis_layout.json --mats petg16 --out out/shelf2/n2.json
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
S = json.load(open(ROOT / "out/shelf2/layout.json"))
B = {b["id"]: b for b in json.load(open(ROOT / "books_real.json"))["books"]}
C = S["C"]

import sys; sys.path.insert(0, str(ROOT))
from layout import book_kg

zc = S["zc"]
params = dict(y0=C["y0"], rows=C["rows"], edge=10.0, cg_margin=10.0, side=C["side"], s_min=C["s_min"],
              cap_t=zc - S["level0"], rod_r=C["bar_h"] / 2, rod_ext=0.0, pier_w=C["pier_w"],
              post=[3.0, 8.0], slip=1.5)
books, low, up = [], [], []
for c in S["cells"]:
    b = dict(B[c["id"]]); b.setdefault("kind", "art" if c["id"] in ("P1", "P2", "R1", "A1") else "pb")
    kg = round(book_kg(b), 3)
    z_foot = c["base_top"] + C["lift"]
    d = dict(id=c["id"], h=c["h"], w=c["w"], t=c["t"], kg=kg, course=c["course"],
             x0=c["x0"], x1=c["x1"], xc=c["xc"], z_foot=z_foot, z_head=c["level"], cg_y=C["y0"] + c["w"] / 2)
    if c["course"] == 0:
        d.update(run="R0", supports=[dict(run=None, x0=c["x0"], x1=c["x1"], base=0.0, shoe=z_foot, rows=None)],
                 shoe=z_foot, base=None, rows_below=None); low.append(c["id"])
    else:
        rows = [r for r in C["rows"] if r <= C["y0"] + c["w"] - 10]
        d.update(run="R1", supports=[dict(run="R0", x0=c["x0"], x1=c["x1"], base=zc, shoe=z_foot - zc, rows=rows)],
                 shoe=z_foot - zc, base="R0", rows_below=rows); up.append(c["id"])
    books.append(d)
W = S["total_w"]
piers = [dict(id=f"Q{k}", course=0, x0=p["x0"], x1=p["x1"], xc=(p["x0"] + p["x1"]) / 2, runs=["R0"], top=zc,
              supports=[dict(run=None, x0=p["x0"], x1=p["x1"], base=0.0)], rows=C["rows"],
              depth=S["depth"] - C["y0"]) for k, p in enumerate(S["piers"])]
piers = []   # 북엔드는 보를 받치지 않는다 (책과 보만으로 선다)
runs = [dict(id="R0", course=0, level=zc, x0=C["pier_w"], x1=W - C["pier_w"], cells=low, upper=up, piers=[], rows=C["rows"], upper_piers=[]),
        dict(id="R1", course=1, level=S["level1"] + C["pad_out"] + C["cover_t"], x0=min(b["x0"] for b in books if b["course"] == 1),
             x1=max(b["x1"] for b in books if b["course"] == 1), cells=up, upper=[], piers=[], rows=[], upper_piers=[])]
out = dict(system="shelf2", params=params, width=W, height=S["height"], books=books, runs=runs, piers=piers)
p = ROOT / "out/shelf2/analysis_layout.json"
p.write_text(json.dumps(out, ensure_ascii=False, indent=1))
print("wrote", p, "books", [(b["id"], b["kg"]) for b in books])
