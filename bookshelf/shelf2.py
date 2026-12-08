"""2안 실물: 일곱 권 책장 (아래 단 = 대 등급 4권, 위 단 = 소 등급 3권).

책이 기둥, 막대가 줄눈 보. 아래 단 덮개 위로 막대 세 줄이 지나가고, 위 단 받침이 그 막대 위에 선다.
아래 단 양 끝에는 막대 끝을 받치는 줄 끝 기둥(pier). 책마다 골조: 받침과 덮개를 네 모서리 기둥(3 × 8)으로 잇고,
기둥은 덮개 구멍 속에서 1.5 mm 떠 있다 (평소에는 하중을 받지 않는다).

좌표: x 벽을 따라 왼→오, y 벽에서 앞으로 (벽 y = 0), z 바닥에서 위로. mm.
출력: shelf2_data.scad (shelf2.scad 가 include), out/shelf2/layout.json
사용법: python3 shelf2.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).parent
BOOKS = {b["id"]: b for b in json.load(open(ROOT / "books_real.json"))["books"]}

LOWER = ["R1", "P1", "P2", "A1"]      # 대: Rams, Pentagram 두꺼운 권, 얇은 권, Ando
UPPER = ["F1", "K1", "K2"]            # 소: FUSE, 현대 건축 1, 2

C = dict(
    y0=5.0,                # 책 뒤끝 (벽에서)
    yp=3.5,                # 받침·덮개 뒤끝 (벽에서). 맨 뒤 막대 줄(15)의 클립 팔이 들어가게 책보다 1.5 뒤로
    rows=[15.0, 95.0, 160.0],  # 막대 줄 (벽에서). FUSE 무게중심(91)이 15–95 줄 밖이라 셋째 줄을 160 으로 당김
    side=3.5,              # 칸 한쪽 옆: 모서리 기둥 3 + 틈 0.5
    gap=0.2,               # 이웃 부품 사이 틈 (한쪽)
    pier_w=8.0,            # 줄 끝 기둥 두께 (눕혀 출력하는 판)
    lift=10.5, drop=2.0,   # 받침판(carrier)+쐐기 높이, 쐐기를 빼면 내려가는 높이
    pad_out=0.75, cover_t=3.5,  # 머리 패드가 덮개 밑으로 나온 높이, 덮개 판 두께 (패드 홈 0.75 포함)
    rod_r=8.0, rod_flat=6.5, rod_top=9.5,  # 막대: 지름 16, 밑면 평평 (중심 −6.5), 위는 45° 로 모아 +9.5 에서 자름
    s_min=14.0,            # 받침 최소 높이 (받침 바닥 3.5 + 받침판·쐐기 10.5)
    up_above=4.0,          # 위 단 받침 밑면 = 막대 중심 + 4 (아래 덮개 클립 팔 끝 +3.4 보다 위)
    up_ceiling=2.5,        # 위 단 받침: 막대 홈 천장 위 최소 두께
)


def build():
    L = [BOOKS[i] for i in LOWER]
    U = [BOOKS[i] for i in UPPER]
    pitch = lambda b: b["t"] + 2 * C["side"]
    lower_w = sum(pitch(b) for b in L)
    total_w = lower_w + 2 * C["pier_w"]

    # 높이
    level0 = max(b["h"] for b in L) + C["s_min"]               # 아래 단 책 머리
    cover0_top = level0 + C["pad_out"] + C["cover_t"]           # = 막대 밑면
    zc = cover0_top + C["rod_flat"]                             # 막대 중심
    up_bottom = zc + C["up_above"]
    up_top_min = zc + C["rod_top"] + C["up_ceiling"]
    level1 = up_top_min + C["lift"] + max(b["h"] for b in U)    # 위 단 책 머리

    cells = []
    x = C["pier_w"]
    for b in L:
        p = pitch(b)
        cells.append(dict(id=b["id"], label=b["label"], course=0, x0=x, x1=x + p, xc=x + p / 2,
                          h=b["h"], w=b["w"], t=b["t"], level=level0,
                          base_z0=0.0, base_top=level0 - b["h"] - C["lift"]))
        x += p
    ux = C["pier_w"] + (lower_w - sum(pitch(b) for b in U)) / 2
    for b in U:
        p = pitch(b)
        cells.append(dict(id=b["id"], label=b["label"], course=1, x0=ux, x1=ux + p, xc=ux + p / 2,
                          h=b["h"], w=b["w"], t=b["t"], level=level1,
                          base_z0=up_bottom, base_top=level1 - b["h"] - C["lift"]))
        ux += p

    # 클립 자리 (막대 줄마다): 아래 단 덮개는 칸 가운데, 위 단 받침은 아래 클립과 3 mm 이상 떨어진 가장 가운데 자리
    CW, MIN_GAP = 8.0, 3.0
    for c in cells:
        c["clips"] = []
    for r in C["rows"]:
        taken = [(C["pier_w"] / 2 - CW / 2, C["pier_w"] / 2 + CW / 2),
                 (total_w - C["pier_w"] / 2 - CW / 2, total_w - C["pier_w"] / 2 + CW / 2)]
        for c in cells:
            if c["course"] == 0:
                c["clips"].append([r, c["xc"]]); taken.append((c["xc"] - CW / 2, c["xc"] + CW / 2))
        for c in cells:
            if c["course"] != 1:
                continue
            if not (r - 10.6 >= C["yp"] and r + 10.6 <= C["y0"] + c["w"]):
                continue  # 이 줄 위에서 클립 팔이 받침 밖으로 나간다 → 홈만
            lo, hi = c["x0"] + C["gap"] + 1 + CW / 2, c["x1"] - C["gap"] - 1 - CW / 2
            best = None
            for k in range(0, 400):
                for s in (1, -1):
                    xc = c["xc"] + s * k * 0.5
                    if lo <= xc <= hi and all(xc + CW / 2 + MIN_GAP <= a or xc - CW / 2 - MIN_GAP >= b2 for a, b2 in taken):
                        best = xc; break
                if best is not None:
                    break
            if best is not None:
                c["clips"].append([r, best]); taken.append((best - CW / 2, best + CW / 2))

    # 무게중심 확인: 위 책은 딛는 막대 줄 두 개 이상, 무게중심이 그 사이 (여유 10)
    for c in cells:
        if c["course"] == 1:
            under = [r for r in C["rows"] if r <= C["y0"] + c["w"] - 10]
            cg = C["y0"] + c["w"] / 2
            c["rows_under"] = under
            c["cg_ok"] = len(under) >= 2 and under[0] + 10 <= cg <= under[-1] - 10

    piers = [dict(x0=0.0, x1=C["pier_w"]), dict(x0=total_w - C["pier_w"], x1=total_w)]
    depth = C["y0"] + max(b["w"] for b in L)
    return dict(C=C, level0=level0, level1=level1, cover0_top=cover0_top, zc=zc, up_bottom=up_bottom,
                total_w=total_w, depth=depth, cells=cells, piers=piers,
                height=level1 + C["pad_out"] + C["cover_t"])


def scad_val(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return f"{v:.3f}".rstrip("0").rstrip(".")
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(scad_val(x) for x in v) + "]"
    raise TypeError(v)


def write(L):
    C = L["C"]
    out = ROOT / "out/shelf2"; out.mkdir(parents=True, exist_ok=True)
    json.dump(L, open(out / "layout.json", "w"), ensure_ascii=False, indent=1)
    lines = ["// shelf2.py 가 만든 파일. 고치지 말 것.", ""]
    for k, v in C.items():
        lines.append(f"{k} = {scad_val(v)};")
    for k in ("level0", "level1", "cover0_top", "zc", "up_bottom", "total_w", "depth", "height"):
        lines.append(f"{k} = {scad_val(L[k])};")
    # 칸: [id, course, x0, x1, xc, h, w, t, level, base_z0, base_top, clips]
    rows = []
    for c in L["cells"]:
        rows.append([c["id"], c["course"], c["x0"], c["x1"], c["xc"], c["h"], c["w"], c["t"], c["level"],
                     c["base_z0"], c["base_top"], c["clips"]])
    lines.append("// [id, course, x0, x1, xc, h, w, t, level, base_z0, base_top, clips[[row, x]]]")
    lines.append("cells = [\n  " + ",\n  ".join(scad_val(r) for r in rows) + "\n];")
    lines.append(f"piers = {scad_val([[p['x0'], p['x1']] for p in L['piers']])};")
    (ROOT / "shelf2_data.scad").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    L = build()
    write(L)
    print(f"width {L['total_w']:.1f}  depth {L['depth']:.1f}  height {L['height']:.2f} mm")
    print(f"level0 {L['level0']}  rod centre {L['zc']:.2f}  level1 {L['level1']:.2f}")
    for c in L["cells"]:
        extra = f"  rows_under {c.get('rows_under')} cg_ok {c.get('cg_ok')}" if c["course"] else ""
        print(f"  {c['id']} c{c['course']} x {c['x0']:.1f}–{c['x1']:.1f}  base {c['base_z0']:.2f}–{c['base_top']:.2f}"
              f"  clips {[(r, round(x, 1)) for r, x in c['clips']]}{extra}")
