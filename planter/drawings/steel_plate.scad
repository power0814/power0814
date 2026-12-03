// 받침 철판 3D (확인용). 500 × 500 × 6, 모서리 R20, PCD 120 위 M5 접시머리 구멍 4개 (아랫면 접시).
W = 500; t = 6; r = 20; pcd = 120; $fn = 64;
difference() {
    linear_extrude(t) offset(r = r) square(W - 2 * r, center = true);
    for (a = [0, 90, 180, 270]) rotate(a) translate([pcd / 2, 0, 0]) {
        translate([0, 0, -1]) cylinder(h = t + 2, d = 5.5);
        translate([0, 0, -0.01]) cylinder(h = 2.5, d1 = 10.5, d2 = 5.5);
    }
}
