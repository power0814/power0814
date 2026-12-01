# Astigma: 난시와 근시가 함께 있는 눈으로 본 영문 서체

글자 하나하나는 대략적인 실루엣(x-height 덩어리, 위로 솟은 획, 아래로 처진 꼬리)만 남는다.
글로 이어 쓰면 이웃 글자와 번져 붙어서 단어 윤곽만 보이고, 어떤 글자인지는 가려낼 수 없다.

![specimen](renders/specimen.png)

## 원리

눈이 흐리게 보는 것은 "점 하나가 망막에 어떤 모양으로 퍼지느냐"(점 퍼짐 함수, PSF)로 설명된다.
`build.py`는 선명한 서체(Liberation Sans)의 글자마다 이 PSF를 실제로 합성곱한 뒤,
그 빛 농도 지도를 다시 윤곽선으로 따서 폰트로 만든다.

![optics](renders/optics.png)

| 효과 | PSF 모양 | 기본값 |
|---|---|---|
| 근시 (초점이 망막 앞에 맺힘) | 원판 (착란원) | 반지름 0.13 em |
| 난시 (한 경선만 초점이 더 어긋남) | 원판이 한 축으로 늘어난 타원 | 축 방향 +0.15 em, 축 15° |
| 난시의 겹상 (단안 복시) | 축 방향으로 밀린 흐린 두 번째 상 | 에너지 40 %, 0.17 em 이동 |

- 난시 축을 거의 수평(15°)으로 두었다. 수직에 가까운 축이면 세로획끼리는 떨어진 채 남아 바코드처럼 보이고,
  수평에 가까우면 세로획과 이웃 글자가 옆으로 녹아 붙어 단어 하나가 덩어리가 된다.
- 글자 폭(advance)은 원래 서체 그대로 두고 번진 부분만 옆 글자 자리로 넘친다. 그래서 단어 안에서는 글자가 붙고
  단어 사이 공백은 남는다. 흐린 눈으로 볼 때도 그렇다.
- `o e c a s`, `n u r`, `b d h k l`처럼 높이가 같은 글자끼리는 거의 같은 덩어리가 된다.

## 두 가지 버전

| 파일 | 방식 | 지원 |
|---|---|---|
| `fonts/Astigma-Solid.ttf` | 빛 농도 0.17을 경계로 한 꽉 찬 윤곽 | 어디서나 (워드, 디자인 툴, 웹) |
| `fonts/Astigma-Soft.ttf` | 농도 0.025–0.24 사이 16단계 윤곽을 반투명하게 겹친 COLRv0 컬러 폰트 | 브라우저, macOS, Windows 10+ |

- 웹용 `.woff2`도 같이 들어 있다.
- Soft는 컬러 폰트라 CSS `color`를 따르지 않고 폰트 안의 색(기본 검정)으로 그려진다.
  다른 색이 필요하면 `python3 build.py --color "#1b2f5e"`처럼 다시 빌드한다. 단계별 투명도는 그대로 유지된다.
- 윤곽 정점은 전부 TrueType의 off-curve 점으로 넣었다. 점 사이에 곡선이 저절로 이어져서 윤곽이 매끈하다.

## 다시 만들기

```sh
pip install fonttools pillow numpy scipy scikit-image brotli
python3 build.py                     # fonts/ 에 TTF·WOFF2 생성
node preview.js                      # renders/specimen.png (Playwright + Chromium)
python3 explain.py                   # renders/optics.png
```

흐림 정도는 인자로 조절한다. 예:

```sh
python3 build.py --defocus 0.07 --astig 0.08        # 약한 시력: 겨우 읽히는 수준
python3 build.py --axis 90                            # 세로 축 난시: 획이 위아래로 번짐
python3 build.py --ghost 0.6 --ghost-shift 0.25       # 겹상을 강하게
python3 build.py --solid-level 0.12                   # Solid를 더 뚱뚱하게
```

## 라이선스

윤곽은 Liberation Sans(SIL Open Font License 1.1)에서 파생했으므로 결과 폰트도 OFL 1.1을 따른다.
