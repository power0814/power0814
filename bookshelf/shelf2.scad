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
clip_w  = 8;      // 클립 폭 (x)
arm_t   = 2.4;    // 클립 팔 두께
lip     = 2.5;    // 클립 턱 높이 (막대 중심에서)
kw_max  = 14;     // 쐐기 폭 최대
shoe_tab = 8; wedge_tab = 16; wedge_front = 8;

function C(k) = cells[i][k];
function cid(c) = c[0];

// ---------- 막대 단면 (y-z, 중심 원점): 지름 16, 밑면 평평, 위는 45° 로 모아 자름
module rod2d(g = 0) {
    intersection() {
        offset(r = g) hull() { circle(r = rod_r); translate([0, rod_r * sqrt(2)]) circle(r = 0.01); }
        translate([-50, -rod_flat - g]) square([100, rod_flat + rod_top + 2 * g]);
    }
}

// 클립 팔 단면 (y-z, 막대 중심 원점, +y 쪽). up = true: 막대 밑에서 올라오는 팔 (덮개·기둥)
module arm2d(z_base) {
    r = rod_r + fit;
    yi = sqrt(r * r - lip * lip);
    polygon(concat(
        [[r, z_base], [r + arm_t, z_base], [r + arm_t, lip + 0.9], [yi + 0.8, lip + 0.9], [yi, lip]],
        [for (a = [asin(lip / r) : -4 : 0]) [r * cos(a), r * sin(a)]]
    ));
}
module clip_up(x, y, z_base, cw = clip_w) {   // 막대 밑 (z_base 는 막대 중심 기준 상대 높이, 음수)
    translate([x - cw / 2, y, zc]) rotate([90, 0, 90]) linear_extrude(cw)
        for (m = [0, 1]) mirror([m, 0]) arm2d(z_base);
}
module clip_down(x, y, z_top) {  // 막대 위에서 내려오는 팔 (위 단 받침)
    translate([x - clip_w / 2, y, zc]) rotate([90, 0, 90]) linear_extrude(clip_w)
        for (m = [0, 1]) mirror([m, 0]) mirror([0, 1]) arm2d(-z_top);
}

// ---------- 칸 기준 치수
function px0(c) = c[2] + gap;          // 부품 x 범위
function px1(c) = c[3] - gap;
function bx0(c) = c[4] - c[7] / 2;     // 책 x 범위
function bx1(c) = c[4] + c[7] / 2;
function yf(c)  = y0 + c[6];           // 책 앞끝
function zbook(c) = c[8] - c[5];       // 책 밑면

// 모서리 기둥 자리 [x, y] (기둥 단면의 앞쪽 아래 모서리)
// 위 단은 받침 밑의 막대 홈을 피해서 놓는다 (기둥 홈이 막대 홈을 뚫지 않게)
band = rod_r + fit + 1.3;
function clash(y) = len([for (r = rows) if (y < r + band && y + post_d > r - band) r]) > 0;
function post_back(c)  = c[1] == 0 ? y0 + 1 : rows[0] + band;
function post_front(c) = let(f = yf(c) - 1 - post_d)
    c[1] == 0 || !clash(f) ? f : [for (r = rows) if (f < r + band && f + post_d > r - band) r][0] - band - post_d;
function posts_xy(c) = [
    for (xx = [c[2] + 0.3, c[3] - 0.3 - post_t]) for (yy = [post_back(c), post_front(c)]) [xx, yy]];

// ---------- 받침
module base(c) {
    difference() {
        translate([px0(c), yp, c[9]]) cube([px1(c) - px0(c), yf(c) - yp, c[10] - c[9]]);
        for (p = posts_xy(c))   // 기둥 홈 (위에서)
            translate([p[0] - post_c, p[1] - post_c, c[10] - pocket])
                cube([post_t + 2 * post_c, post_d + 2 * post_c, pocket + 1]);
        if (c[1] == 1)          // 위 단: 막대 홈
            for (r = rows) translate([px0(c) - 1, r, zc - fit]) rotate([90, 0, 90])
                linear_extrude(px1(c) - px0(c) + 2) rod2d(fit);
    }
    if (c[1] == 1)
        for (k = c[11]) clip_down(k[1], k[0], up_above);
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
module cover(c) {
    z0 = c[8] + pad_out; z1 = z0 + cover_t;
    difference() {
        translate([px0(c), yp, z0]) cube([px1(c) - px0(c), yf(c) - yp, cover_t]);
        // TPU 머리 패드 홈 (book_mat.scad 와 같은 크기: 책 머리 면 + 사방 pad_fit, R3.2, 깊이 = 패드 1.5 − pad_out)
        translate([bx0(c) - pad_fit, y0 - pad_fit, z0 - 1]) linear_extrude(1 + (1.5 - pad_out))
            offset(r = 3 + pad_fit) offset(delta = -3) square([c[7], c[6]]);
        for (p = posts_xy(c))
            translate([p[0] - post_c, p[1] - post_c, z0 - 1]) cube([post_t + 2 * post_c, post_d + 2 * post_c, hole + 1]);
    }
    if (c[1] == 0)
        for (k = c[11]) clip_up(k[1], k[0], -rod_flat);
}

// ---------- 모서리 기둥: 받침 홈 바닥 → 덮개 구멍 천장 − slip
function post_len(c) = (c[8] + pad_out + hole - slip) - (c[10] - pocket);
module post(c, p) { translate([p[0], p[1], c[10] - pocket]) cube([post_t, post_d, post_len(c)]); }

// ---------- 막대와 줄 끝 기둥
module rod(r) {
    translate([gap, r, zc]) rotate([90, 0, 90]) linear_extrude(total_w - 2 * gap) rod2d();
}
// 줄 끝 기둥: 아래 단 책 깊이만큼의 X 자 버팀 틀 (앞뒤 다리 + 위아래 가로대 + 대각선 둘). 눕혀 출력한다.
pier_y1 = depth;
leg_w  = 10;    // 앞뒤 다리 폭
rail_b = 10;    // 아래 가로대
rail_t = 12;    // 위 가로대 (막대 클립이 선다)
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
    }
    for (r = rows) clip_up((p[0] + p[1]) / 2, r, -rod_flat, p[1] - p[0] - 2 * gap);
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

olive = "#748C45"; olive_d = "#5E7236";
module assembly() {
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
    color(olive) for (p = piers) pier(p);
    color(olive_d) brace();
}

// 시험 조각: 막대 40 mm + 덮개 클립 (판 20 × 30) + 위 단 받침 클립 (막대 홈이 있는 판, 뒤집어 출력)
module clip_test() {
    translate([0, 0, rod_flat]) rotate([90, 0, 90]) linear_extrude(40) rod2d();
    translate([0, 30, 0]) {
        translate([0, -15, 0]) cube([20, 30, cover_t]);
        translate([0, 0, cover_t + rod_flat - zc]) clip_up(10, 0, -rod_flat);
    }
    t_up = rod_top + up_ceiling - up_above;   // 받침 판 두께 (밑면 = 막대 중심 + up_above)
    translate([0, 70, up_above + t_up]) mirror([0, 0, 1]) translate([0, 0, -zc]) {
        difference() {
            translate([0, -15, zc + up_above]) cube([20, 30, t_up]);
            translate([-1, 0, zc - fit]) rotate([90, 0, 90]) linear_extrude(22) rod2d(fit);
        }
        clip_down(10, 0, up_above);
    }
}

// ---------- 선택
c = cells[min(i, len(cells) - 1)];
if (part == "assembly") assembly();
else if (part == "base") {
    if (print) {
        if (c[1] == 1) translate([-px0(c), -yp, c[10]]) mirror([0, 0, 1]) base(c);
        else translate([-px0(c), -yp, -c[9]]) base(c);
    } else base(c);
}
else if (part == "wedge")   { if (print) translate([-c[4], -y0, -c[10]]) wedge(c); else wedge(c); }
else if (part == "carrier") { if (print) translate([-c[4], -y0, -(c[10] + drop)]) carrier(c); else carrier(c); }
else if (part == "cover")   { if (print) translate([-px0(c), -yp, -(c[8] + pad_out)]) cover(c); else cover(c); }
else if (part == "post")    { if (print) cube([post_len(c), post_d, post_t]); else for (p = posts_xy(c)) post(c, p); }
else if (part == "rod")     { if (print) translate([-gap, -rows[j], -(zc - rod_flat)]) rod(rows[j]); else rod(rows[j]); }
else if (part == "pier")    { if (print) rotate([0, -90, 0]) translate([-(piers[j][0] + gap), -yp, 0]) pier(piers[j]); else pier(piers[j]); }
else if (part == "brace")   { if (print) linear_extrude(brace_t) brace2d(); else brace(); }
else if (part == "clip_test") clip_test();

echo(str("SHELF ", total_w, " x ", depth, " x ", height, " mm; rod centre ", zc));
for (c = cells) echo(str("CELL ", c[0], " post_len ", post_len(c), " base ", c[9], "–", c[10]));
