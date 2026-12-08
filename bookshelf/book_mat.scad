// 책 머리 TPU 패드 (2안: 덮개 밑, 책 머리에 닿는 자리. 원래 1.5 mm 코르크 자리)
// 책 머리 면 = 두께 × 너비. 그 크기 그대로 1.5 mm 판을 TPU 로 뽑는다.
// 역할: 덮개가 누르는 하드커버 표지 모서리에 자국이 나지 않게 하고, 책 높이 오차(±0.5 mm 안팎)를 흡수한다.
//
// 덮개 쪽 홈 (덮개를 설계할 때 이 값을 쓴다. 콘솔에 RECESS 로 찍힌다):
//   홈 크기   = 패드 + 2 × fit_xy  (모서리 반지름도 r + fit_xy)
//   홈 깊이   = pad_h - pad_out
//   패드는 홈에 끼워져 pad_out 만큼 밑으로 나와 책 머리에 닿는다. 접착제 없이 끼움.
//   높이 계산에서는 코르크 1.5 대신 pad_out 을 쓰고, 덮개 판은 홈 깊이만큼 두꺼워진다.
//
// part = "set"     books 의 패드를 한 판에 나란히 (TPU)
//        "one"     books[idx] 하나 (TPU)
//        "coupon"  홈 모서리 맞춤 시험 조각 (PETG). 패드 한 모서리를 끼워 보고 fit_xy 를 정한다
// openscad -o stl/headpad_set.stl book_mat.scad
// openscad -o stl/headpad_53x212.stl -D 'part="one"' -D idx=0 book_mat.scad
// openscad -o stl/headpad_coupon.stl -D 'part="coupon"' book_mat.scad

books = [   // [두께 t, 너비 w] mm — 실측
    [53, 212],   // Pentagram: Living by Design, 두꺼운 권
    [42, 212],   // Pentagram: Living by Design, 얇은 권
    [35, 172],   // FUSE 1-20
    [34, 153],   // 현대 건축: 비판적 역사 1 (한국어판) — 너비는 2권과 같다고 가정
    [43, 153],   // 현대 건축: 비판적 역사 2 (한국어판)
    [25, 191],   // Tadao Ando 0
    [42, 212],   // As Little Design as Possible (Dieter Rams)
];
pad_h   = 1.5;   // 패드 두께 (원래 코르크 두께)
pad_out = 0.75;  // 홈 밖으로 나와 책에 닿는 높이
fit_xy  = 0.2;   // 홈과 패드 사이 한쪽 틈 (TPU 는 살짝 눌러 끼우면 잡힌다)
r       = 3;     // 모서리 둥글기 (평면)
ch      = 0.4;   // 책 쪽 모서리 모따기 (출력할 때 위, 끼우면 책 쪽)
gap     = 6;
part    = "set";
idx     = 0;
$fn     = 48;

module rrect(x, y, rr) { offset(r = rr) offset(delta = -rr) square([x, y]); }

module pad(t, w) {
    linear_extrude(pad_h - ch) rrect(t, w, r);
    hull() {
        translate([0, 0, pad_h - ch]) linear_extrude(0.01) rrect(t, w, r);
        translate([ch, ch, pad_h - 0.01]) linear_extrude(0.01) rrect(t - 2 * ch, w - 2 * ch, r - ch);
    }
}

// 덮개 판의 한 모서리를 떼어 낸 시험 조각: 40 × 40, 두께 = 홈 깊이 + 2.5
module coupon() {
    cw = 40; th = (pad_h - pad_out) + 2.5;
    difference() {
        cube([cw, cw, th]);
        translate([6 - fit_xy, 6 - fit_xy, th - (pad_h - pad_out)])
            linear_extrude(pad_h) rrect(cw, cw, r + fit_xy);   // 홈 한 모서리 (두 변은 조각 밖으로 열린다)
    }
}

function xoff(i) = i == 0 ? 0 : xoff(i - 1) + books[i - 1][0] + gap;

if (part == "one") pad(books[idx][0], books[idx][1]);
else if (part == "coupon") coupon();
else for (i = [0 : len(books) - 1])   // 길게 눕혀 y 로 쌓는다: 너비 합 + 틈 ≤ 320
    translate([0, xoff(i), 0]) translate([books[i][1], 0, 0]) rotate(90) pad(books[i][0], books[i][1]);

for (b = books) {
    echo(str("PAD ", b[0], " x ", b[1], " x ", pad_h, " mm"));
    echo(str("RECESS ", b[0] + 2 * fit_xy, " x ", b[1] + 2 * fit_xy, " mm, R", r + fit_xy, ", depth ", pad_h - pad_out, " mm, pad out ", pad_out, " mm"));
}
