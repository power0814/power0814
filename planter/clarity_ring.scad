// 투명도 비교 고리: 실물 코어 벽(바깥 지름 90, 두께 2.5)을 높이 30 mm 로 자른 고리.
// 같은 고리를 설정만 바꿔 뽑아 나란히 비교한다 (벽 수, 속도, 층 높이, 건조 전후).
// 위 끝 바깥에 작은 홈 n 개로 고리를 구분한다 (A = 1, B = 2, C = 3 …).
// part = "ring" (n 개 홈) / openscad -o stl/test/clarity_ring_1.stl -D n=1 clarity_ring.scad

Ro = 45;      // 바깥 반지름 (실물 코어)
t  = 2.5;     // 벽 (실물 코어 wc)
h  = 30;
n  = 1;       // 구분 홈 개수
$fn = 160;

difference() {
    cylinder(h = h, r = Ro);
    translate([0, 0, -1]) cylinder(h = h + 2, r = Ro - t);
    for (i = [0 : n - 1]) rotate(i * 8)
        translate([Ro - 0.8, -1, h - 4]) cube([2, 2, 5]);   // 위 끝 바깥 홈 (폭 2, 깊이 0.8, 높이 4)
}
