// 2안 실물: 일곱 권 책장 부품 (shelf2.py 로 shelf2_data.scad 를 먼저 만든다)
// 좌표: x 벽을 따라, y 벽에서 앞으로, z 위로. mm.
//
// part = "assembly"  전체 (책 포함)
//        "base" / "carrier" / "wedge" / "cover" / "post"  책마다 — i 로 칸 번호 (0–6, cells 순서)
//        "rod"   j = 0, 1, 2 (막대 줄)
//        "pier"  j = 0, 1
//        "clip_test"  클립 맞춤 시험: 막대 조각 + 덮개 클립 조각 + 위 단 받침 클립 조각
// print = true 이면 출력 방향으로 눕혀 원점에 놓는다.
//
// 부품 (칸마다, 아래→위)
//   받침 base    : 바닥(아래 단) 또는 막대 위(위 단)에 서는 판. 책 높이 차를 흡수한다. 모서리 기둥 홈.
//   쐐기 wedge   : 받침 위, 앞 8 → 뒤 2 mm 경사. 먼저 빼면 받침판이 2 mm 내려가 하중이 풀린다.
//   받침판 carrier: 책이 서는 판. 밑면 홈이 쐐기에 얹힌다. 책과 함께 앞으로 빠진다.
//   (책)
//   TPU 머리 패드 (book_mat.scad) → 덮개 cover 밑 홈
//   덮개 cover   : 아래 단은 윗면에 막대 클립. 모서리 기둥 구멍 (1.5 mm 미끄럼).
//   모서리 기둥 post (3 × 8) : 받침 홈에 꽂고 덮개 구멍에 들어간다.

include <shelf2_data.scad>

part  = "assembly";
i     = 0;
j     = 0;
print = false;
$fn   = 64;

// 맞춤 값
fit     = 0.2;    // 막대 둘레 틈, 클립 유격
post_t  = 3.0;  post_d = 8.0;   // 모서리 기둥 단면 (x, y)
post_c  = 0.2;    // 기둥 홈 틈 (한쪽)
pocket  = 3.0;    // 받침 기둥 홈 깊이
hole    = 3.0;    // 덮개 기둥 구멍 깊이 (기둥이 1.5 들어가고 1.5 떠 있다)
slip    = 1.5;
pad_fit = 0.2;    // TPU 패드 홈 틈 (book_mat.scad 의 fit_xy 와 같게)
kw_max  = 14;     // 쐐기 폭 최대
shoe_tab = 8; wedge_tab = 16; wedge_front = 8;
peg_d   = 6.0;    // 위 단 받침 똑딱 핀
peg_h   = 3.0;    // 보 윗면에서 걸림턱까지
hole_d  = 6.6;  under_d = 8.2;  under_h = 3.0;   // 보의 핀 구멍과 그 아래 넓힌 턱

function C(k) = cells[i][k];
function cid(c) = c[0];

// ---------- 보 단면 (y-z, 보 밑면 가운데 원점): 폭 22 × 높이 12, 위 두 모서리 45° 모따기
module bar2d() {
    w = bar_w / 2; h = bar_h; c = bar_ch;
    polygon([[-w, 0], [w, 0], [w, h - c], [w - c, h], [-w + c, h], [-w, h - c]]);
}
// 보 홈 (덮개·줄 끝 기둥 윗면): 보 + 사방 fit, 위 모서리에 보 모따기를 덮는 45° 턱 (위로 빠지지 않게, 위아래 유격 fit)
module channel2d() {
    w = bar_w / 2 + fit; h = bar_h; k = -bar_w / 2 - h + bar_ch - fit * sqrt(2);   // 턱 빗면: x − z = k
    difference() {
        translate([-w, -1]) square([2 * w, h + 2]);
        for (m = [0, 1]) mirror([m, 0]) polygon([[-w, -w - k], [-w, h + 1.01], [h + 1.01 + k, h + 1.01], [h + k, h]]);
    }
}
module channel(x0, x1, r) {   // x0..x1 구간, 보 줄 r
    translate([x0, r, zc - bar_h / 2]) rotate([90, 0, 90]) linear_extrude(x1 - x0) channel2d();
}
// 똑딱 핀: 위 단 받침 밑면(z_b)에서 아래로. 갈라진 핀 끝 턱이 보 구멍 밑 넓힌 자리에 걸린다 (위아래 유격 fit)
module peg(x, y, z_b) {
    translate([x, y, z_b]) mirror([0, 0, 1]) difference() {
        union() {
            cylinder(d = peg_d, h = peg_h + fit);
            translate([0, 0, peg_h + fit]) cylinder(d1 = under_d - 0.8, d2 = peg_d - 0.6, h = 2.2);
        }
        translate([-0.8, -5, 1.2]) cube([1.6, 10, 10]);   // 가운데 틈: 끼울 때 오므라든다
    }
}
module peg_hole(x, y) {
    translate([x, y, zc + bar_h / 2 - peg_h - 0.01]) cylinder(d = hole_d, h = peg_h + 1);
    translate([x, y, zc + bar_h / 2 - peg_h - under_h]) cylinder(d = under_d, h = under_h);
}

// ---------- 칸 기준 치수
function px0(c) = c[2] + gap;          // 부품 x 범위
function px1(c) = c[3] - gap;
function bx0(c) = c[4] - c[7] / 2;     // 책 x 범위
function bx1(c) = c[4] + c[7] / 2;
function yf(c)  = y0 + c[6];           // 책 앞끝
function zbook(c) = c[8] - c[5];       // 책 밑면

// 모서리 기둥 자리 [x, y] (기둥 단면의 앞쪽 아래 모서리)
// 보 홈을 피해서 놓는다 (아래 단 덮개의 기둥 구멍이 보 홈을 뚫지 않게)
band = bar_w / 2 + fit + 1.3;
function clash(y) = len([for (r = rows) if (y < r + band && y + post_d > r - band) r]) > 0;
function post_back(c)  = clash(y0 + 1) ? rows[0] + band : y0 + 1;
function post_front(c) = let(f = yf(c) - 1 - post_d)
    !clash(f) ? f : [for (r = rows) if (f < r + band && f + post_d > r - band) r][0] - band - post_d;
function posts_xy(c) = [
    for (xx = [c[2] + 0.3, c[3] - 0.3 - post_t]) for (yy = [post_back(c), post_front(c)]) [xx, yy]];

// ---------- 받침
// 아래 단 양 끝 칸: 받침 바깥쪽에 북엔드 판을 붙인다 (책이 옆으로 밀리지 않게). 보는 받치지 않는다.
function end_side(c) = c[1] != 0 ? 0 : (abs(c[2] - piers[0][1]) < 0.01 ? -1 : (abs(c[3] - piers[1][0]) < 0.01 ? 1 : 0));
// 북엔드: 뒤가 높고 앞으로 낮아지며 책보다 bookend_ext 만큼 앞으로 나온 삼각형 판. 앞 끝이 넘어짐의 받침점이 된다.
bookend_tip = depth + bookend_ext;
module bookend(c) {
    s = end_side(c);
    p = s < 0 ? piers[0] : piers[1];
    translate([p[0] + gap, 0, 0]) rotate([90, 0, 90]) linear_extrude(p[1] - p[0] - 2 * gap)
        polygon([[yp, 0], [bookend_tip, 0], [bookend_tip, bookend_foot], [yp, bookend_h]]);
    // 판과 받침을 잇는 띠 (틈 0.2 를 메운다)
    translate([s < 0 ? p[1] - gap - 0.01 : c[3] - gap - 0.01, yp, 0]) cube([2 * gap + 0.02, yf(c) - yp, c[10]]);
}
// 나비장: 이웃한 아래 단 받침 밑면의 나비 모양 홈에 쐐기를 끼워 묶는다 (책 아래가 서로 따로 놀지 않게).
// 받침 높이가 서로 달라서 밑면에 낸다: 바닥에 나비장을 놓고 그 위에 받침을 내려 앉힌다.
key_l = 24; key_end = 14; key_waist = 7; key_t = 2.8; key_pocket = 3.0; key_c = 0.15;
module key2d(g = 0) {
    offset(delta = g) polygon([[-key_l / 2, -key_end / 2], [0, -key_waist / 2], [key_l / 2, -key_end / 2],
                               [key_l / 2, key_end / 2], [0, key_waist / 2], [-key_l / 2, key_end / 2]]);
}
lower = [for (c = cells) if (c[1] == 0) c];
// [x 이음매, y] 목록: 이웃 쌍마다 두 개 (얕은 쪽 깊이의 35%, 70%)
keys = [for (k = [0 : len(lower) - 2]) let(a = lower[k], b = lower[k + 1], w = min(a[6], b[6]))
            for (f = [0.35, 0.70]) [a[3], y0 + w * f]];
module key_pockets(c) {
    for (q = keys) if (q[0] > c[2] - 1 && q[0] < c[3] + 1)
        translate([q[0], q[1], -1]) linear_extrude(key_pocket + 1) key2d(key_c);
}
module key(q, z) { translate([q[0], q[1], z]) linear_extrude(key_t) key2d(); }
module base(c) {
    if (end_side(c) != 0) bookend(c);
    difference() {
        translate([px0(c), yp, c[9]]) cube([px1(c) - px0(c), yf(c) - yp, c[10] - c[9]]);
        if (c[1] == 0) key_pockets(c);
        for (p = posts_xy(c))   // 기둥 홈 (위에서)
            translate([p[0] - post_c, p[1] - post_c, c[10] - pocket])
                cube([post_t + 2 * post_c, post_d + 2 * post_c, pocket + 1]);
    }
    if (c[1] == 1)
        for (k = c[11]) peg(k[1], k[0], c[9]);
}

// ---------- 쐐기와 받침판 (book_module.scad 의 것을 칸 좌표로)
function kw(c) = max(5, min(kw_max, c[7] - 6));
module wedge_solid(c, g = 0) {
    x0 = c[4] - kw(c) / 2 - g; ww = kw(c) + 2 * g; z = c[10];
    hull() {
        translate([x0, yf(c) - 0.01, z]) cube([ww, 0.01, wedge_front]);
        translate([x0, y0 + 10, z]) cube([ww, 0.01, drop]);
    }
    translate([x0, yf(c), z]) cube([ww, wedge_tab, wedge_front]);
}
module wedge(c) {
    difference() {
        wedge_solid(c);
        translate([c[4], yf(c) + wedge_tab - 5, c[10] - 1]) cylinder(d = 4, h = wedge_front + 2);
    }
}
module carrier(c) {
    x0 = bx0(c) + 0.1; x1 = bx1(c) - 0.1;
    difference() {
        translate([x0, y0, c[10] + drop]) cube([x1 - x0, c[6] + shoe_tab, lift - drop]);
        wedge_solid(c, 0.3);
    }
}

// ---------- 덮개
function cov_t(c) = c[1] == 0 ? cover0_t : cover_t;
module cover(c) {
    z0 = c[8] + pad_out;
    difference() {
        translate([px0(c), yp, z0]) cube([px1(c) - px0(c), yf(c) - yp, cov_t(c)]);
        if (c[1] == 0) for (r = rows) channel(px0(c) - 1, px1(c) + 1, r);
        // TPU 머리 패드 홈 (book_mat.scad 와 같은 크기: 책 머리 면 + 사방 pad_fit, R3.2, 깊이 = 패드 1.5 − pad_out)
        translate([bx0(c) - pad_fit, y0 - pad_fit, z0 - 1]) linear_extrude(1 + (1.5 - pad_out))
            offset(r = 3 + pad_fit) offset(delta = -3) square([c[7], c[6]]);
        for (p = posts_xy(c))
            translate([p[0] - post_c, p[1] - post_c, z0 - 1]) cube([post_t + 2 * post_c, post_d + 2 * post_c, hole + 1]);
    }
}

// ---------- 모서리 기둥: 받침 홈 바닥 → 덮개 구멍 천장 − slip
function post_len(c) = (c[8] + pad_out + hole - slip) - (c[10] - pocket);
module post(c, p) { translate([p[0], p[1], c[10] - pocket]) cube([post_t, post_d, post_len(c)]); }

// ---------- 보와 줄 끝 기둥
module rod(r) {   // 보 (이름은 예전 막대 그대로). 아래 단 덮개들 위로만 걸친다
    difference() {
        translate([piers[0][1] + gap, r, zc - bar_h / 2]) rotate([90, 0, 90]) linear_extrude(piers[1][0] - piers[0][1] - 2 * gap) bar2d();
        for (c = cells) if (c[1] == 1) for (k = c[11]) if (k[0] == r) peg_hole(k[1], r);
    }
}
// 줄 끝 기둥: 아래 단 책 깊이만큼의 X 자 버팀 틀 (앞뒤 다리 + 위아래 가로대 + 대각선 둘). 눕혀 출력한다.
pier_y1 = depth;
leg_w  = 10;    // 앞뒤 다리 폭
rail_b = 10;    // 아래 가로대
rail_t = 16;    // 위 가로대 (윗면에 보 홈)
diag_w = 8;     // 대각선 폭
module pier2d() {   // (y, z)
    W = pier_y1 - yp; H = cover0_top;
    difference() { square([W, H]); translate([leg_w, rail_b]) square([W - 2 * leg_w, H - rail_b - rail_t]); }
    intersection() {
        translate([leg_w, rail_b]) square([W - 2 * leg_w, H - rail_b - rail_t]);
        for (d = [[[leg_w, rail_b], [W - leg_w, H - rail_t]], [[W - leg_w, rail_b], [leg_w, H - rail_t]]])
            hull() for (q = d) translate(q) circle(d = diag_w * 1.15, $fn = 24);
    }
}
module pier(p) {
    difference() {
        translate([p[0] + gap, yp, 0]) rotate([90, 0, 90]) linear_extrude(p[1] - p[0] - 2 * gap) pier2d();
        for (z = brace_holes)   // 뒷면 버팀 나사 자리 (M3 를 바로 박는 구멍)
            translate([(p[0] + p[1]) / 2, yp - 1, z]) rotate([-90, 0, 0]) cylinder(d = 2.6, h = 1 + 9, $fn = 16);
        for (r = rows) channel(p[0], p[1], r);
    }
}

// 뒷면 X 자 버팀: 두 줄 끝 기둥의 뒷다리를 잇는 판 틀. 책장 길이 방향(x)으로 흔들리지 않게 잡는다.
// 기둥 뒷면(y = yp)에 붙고 M3 나사 6개로 고정. 벽에서 brace_t 만큼 책장이 앞으로 나온다.
brace_t     = 5.0;
brace_holes = [25, cover0_top / 2, cover0_top - 25];
module brace2d() {   // (x, z)
    W = total_w - 2 * gap; H = cover0_top; lw = pier_w - 2 * gap;
    difference() {
        union() {
            difference() { square([W, H]); translate([lw, rail_b]) square([W - 2 * lw, H - rail_b - rail_t]); }
            intersection() {
                translate([lw, rail_b]) square([W - 2 * lw, H - rail_b - rail_t]);
                for (d = [[[lw, rail_b], [W - lw, H - rail_t]], [[W - lw, rail_b], [lw, H - rail_t]]])
                    hull() for (q = d) translate(q) circle(d = diag_w * 1.15, $fn = 24);
            }
        }
        for (x = [lw / 2, W - lw / 2], z = brace_holes) translate([x, z]) circle(d = 3.4, $fn = 16);
    }
}
module brace() {
    translate([gap, yp - 0.2, 0]) rotate([90, 0, 0]) linear_extrude(brace_t) brace2d();
}

// ---------- 책 (미리보기)
module book(c) { translate([bx0(c), y0, zbook(c)]) cube([c[7], c[6], c[5]]); }
module headpad(c) {
    translate([bx0(c), y0, c[8]]) linear_extrude(1.5)
        offset(r = 3) offset(delta = -3) square([c[7], c[6]]);
}

// ---------- 출력 방향
module place(kind, c = undef) {
    if (!print) children();
    else if (kind == "flip")   // 윗면을 판에 (위 단 받침)
        translate([0, 0, c]) mirror([0, 0, 1]) children();
    else children();
}

// 바닥 철판 (기단): 책장 뒤끝에 맞추고 앞으로 나온다. 받침을 밑에서 나사로 잡는다.
plinth    = false;
plinth_t  = 6;
plinth_w  = 300;          // x
plinth_d  = 320;          // y (벽 쪽 0 부터)
plinth_r  = 6;            // 모서리 둥글기
module plinth_plate() {
    translate([total_w / 2 - plinth_w / 2, 0, -plinth_t]) linear_extrude(plinth_t)
        offset(r = plinth_r) offset(delta = -plinth_r) square([plinth_w, plinth_d]);
}

olive = "#748C45"; olive_d = "#5E7236";
module assembly() {
    if (plinth) color("#A3A8AD") plinth_plate();
    for (q = keys) color(olive_d) key(q, 0);
    for (c = cells) {
        color(olive) base(c);
        color(olive_d) wedge(c);
        color(olive) carrier(c);
        color("#3B3B3B") headpad(c);
        color(olive, 0.85) cover(c);
        color(olive_d) for (p = posts_xy(c)) post(c, p);
        color(c[1] == 0 ? "#B9B2A6" : "#D8D2C6", 0.9) book(c);
    }
    color(olive_d) for (r = rows) rod(r);
}

// 시험 조각: 보 40 mm (핀 구멍 하나) + 아래 단 덮개 보 홈 조각 20 mm + 위 단 받침 똑딱 핀 조각
module clip_test() {
    zb = zc - bar_h / 2;
    translate([0, 0, -zb]) difference() {   // 보 조각
        translate([0, 0, zb]) rotate([90, 0, 90]) linear_extrude(40) bar2d();
        peg_hole(20, 0);
    }
    translate([0, 40, -(cover0_top - cover0_t)]) difference() {   // 덮개 조각 (밑면을 판에)
        translate([0, -18, cover0_top - cover0_t]) cube([20, 36, cover0_t]);
        channel(-1, 21, 0);
    }
    translate([30, 40, 0]) {   // 받침 조각 (뒤집어 출력: 핀이 위)
        translate([-10, -10, 0]) cube([20, 20, 4]);
        translate([0, 0, 4]) mirror([0, 0, 1]) peg(0, 0, 0);
    }
}

// ---------- 선택
c = cells[min(i, len(cells) - 1)];
if (part == "assembly") assembly();
else if (part == "base") {
    if (print) {
        if (end_side(c) < 0) rotate([0, -90, 0]) translate([-(piers[0][0] + gap), -yp, 0]) base(c);       // 북엔드 판을 판에 눕힌다
        else if (end_side(c) > 0) rotate([0, 90, 0]) translate([-(piers[1][1] - gap), -yp, 0]) base(c);
        else if (c[1] == 1) translate([-px0(c), -yp, c[10]]) mirror([0, 0, 1]) base(c);
        else translate([-px0(c), -yp, -c[9]]) base(c);
    } else base(c);
}
else if (part == "wedge")   { if (print) translate([-c[4], -y0, -c[10]]) wedge(c); else wedge(c); }
else if (part == "carrier") { if (print) translate([-c[4], -y0, -(c[10] + drop)]) carrier(c); else carrier(c); }
else if (part == "cover")   { if (print) translate([-px0(c), -yp, -(c[8] + pad_out)]) cover(c); else cover(c); }
else if (part == "post")    { if (print) cube([post_len(c), post_d, post_t]); else for (p = posts_xy(c)) post(c, p); }
else if (part == "rod")     { if (print) translate([-(piers[0][1] + gap), -rows[j], -(zc - bar_h / 2)]) rod(rows[j]); else rod(rows[j]); }
else if (part == "pier")    { if (print) rotate([0, -90, 0]) translate([-(piers[j][0] + gap), -yp, 0]) pier(piers[j]); else pier(piers[j]); }
else if (part == "brace")   { if (print) linear_extrude(brace_t) brace2d(); else brace(); }
else if (part == "key")     { linear_extrude(key_t) key2d(); }
else if (part == "clip_test") clip_test();

echo(str("SHELF ", total_w, " x ", depth, " x ", height, " mm; rod centre ", zc));
for (c = cells) echo(str("CELL ", c[0], " post_len ", post_len(c), " base ", c[9], "–", c[10]));
