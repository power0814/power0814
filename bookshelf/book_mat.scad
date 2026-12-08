// 책 밑에 까는 TPU 판 (책 한 권에 한 장)
// 책을 세웠을 때 바닥에 닿는 면 = 두께 × 너비(깊이). 그 크기 그대로 2 mm 판을 뽑는다.
// part = "set"  books 의 판을 한 판(330 × 320 bed)에 나란히
//        "one"  books[idx] 하나
// openscad -o stl/book_mat_set.stl book_mat.scad
// openscad -o stl/book_mat_53x212.stl -D 'part="one"' -D idx=0 book_mat.scad

books = [   // [두께 t, 너비 w] mm — 실측
    [53, 212],   // Pentagram: Living by Design, 두꺼운 권
    [42, 212],   // Pentagram: Living by Design, 얇은 권
];
mat_h = 2;      // 판 두께
r     = 3;      // 모서리 둥글기 (평면)
ch    = 0.4;    // 위 모서리 모따기 (손에 걸리지 않게)
gap   = 10;     // 한 판에 올릴 때 간격
part  = "set";
idx   = 0;
$fn   = 48;

module rrect(x, y, rr) {
    offset(r = rr) offset(delta = -rr) square([x, y]);
}

module mat(t, w) {
    // 아래 (h - ch) 는 곧게, 위 ch 는 안쪽으로 모따기
    linear_extrude(mat_h - ch) rrect(t, w, r);
    hull() {
        translate([0, 0, mat_h - ch]) linear_extrude(0.01) rrect(t, w, r);
        translate([ch, ch, mat_h - 0.01]) linear_extrude(0.01) rrect(t - 2 * ch, w - 2 * ch, r - ch);
    }
}

function xoff(i) = i == 0 ? 0 : xoff(i - 1) + books[i - 1][0] + gap;

if (part == "one") mat(books[idx][0], books[idx][1]);
else for (i = [0 : len(books) - 1]) translate([xoff(i), 0, 0]) mat(books[i][0], books[i][1]);

for (b = books) echo(str("MAT ", b[0], " x ", b[1], " x ", mat_h, " mm"));
echo(str("SET_EXTENT ", xoff(len(books) - 1) + books[len(books) - 1][0], " x ", max([for (b = books) b[1]]), " mm"));
