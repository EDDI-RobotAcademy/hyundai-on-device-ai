# Lab 3 — 매 프레임 처리하기, 그리고 프레임 차이가 말해 주지 않는 것

**본문 12~14, 16, 20절 · Python + OpenCV · 1시수**

## 1단계: 프레임마다 흑백 → 블러 → Canny

```bash
python3 frame_pipeline.py process
python3 frame_pipeline.py process --resize 320x180
```

본문 13절의 처리를 모든 프레임에 적용한다. `outputs/`에 첫 프레임의 `frame_original.png`, `frame_gray.png`, `frame_edges.png`와 에지 영상 `edges.mp4`를 저장한다.

`edges.mp4`는 저장한 뒤 **다시 열어 프레임 수를 센다.** Lab 1 6구역에서 본 것처럼 `VideoWriter`는 크기·채널이 맞지 않는 프레임을 오류 없이 건너뛰기 때문이다. 흑백 프레임은 `isColor=False`로 저장한다.

`--resize`로 크기를 줄이면 시간과 에지가 어떻게 달라지는지 비교한다 (본문 12절).

## 2단계: 프레임 차분

```bash
python3 frame_pipeline.py difference
python3 frame_pipeline.py difference --threshold 5
python3 frame_pipeline.py difference --codec MJPG    # Lab 1에서 --codec MJPG로 .avi를 만든 경우
```

Lab 1의 세 영상에서 이웃 프레임의 흑백 차이(`cv2.absdiff`)를 구하고, 차이가 threshold보다 큰 픽셀을 "바뀐 픽셀"로 센다. 첫 두 프레임의 바뀐 픽셀을 `outputs/difference_<영상>_00_01.png`로 저장한다.

worksheet 3번에 먼저 예측한다: 세 영상 중 "바뀐 픽셀"이 가장 많은 것은? 그 영상에서 물체가 움직였는가?

## 해석 질문

1. `pan`은 물체가 하나도 움직이지 않았는데 바뀐 픽셀이 가장 많다. 차량에 단 카메라에서 프레임 차분으로 "움직이는 물체"를 찾으면 어떤 문제가 생기는가?
2. `lighting`에서 23→24번 쌍만 크게 바뀌었다. 이것을 "침입 감지"로 판단하면 무엇이 문제인가? 어떤 정보를 함께 봐야 하는가?
3. `--threshold 5`로 낮추면 `object`의 바뀐 영역이 화면 전체로 넓어진다. 왜 그런가? (센서 잡음과 압축)

## Windows PC에서

`python3` 대신 `python`. 이 PC(opencv-python 5.1.0.95)에서 확인한 값:

- `process`: 48프레임, 한 장 중앙값 0.149 ms (흑백 0.016, 블러 0.039, Canny 0.088), `edges.mp4` 다시 읽기 48 / 48
- `difference` (threshold 25): pan 바뀐 픽셀 중앙값 4.50%, 첫 쌍의 바뀐 영역 x 110~615 (화면 폭 대부분). object 0.35%, x 110~160, y 15~55 (상자 자리). lighting 평소 0.00%, 23→24번 쌍만 36.76%
- threshold 5: object의 바뀐 영역이 x 104~598, y 9~359로 넓어졌다

## 검증

```bash
python3 -m unittest discover -s . -v
```

- 모든 프레임 처리, 파일 4개 저장, `edges.mp4`를 다시 읽으면 48장, 결과가 본문 13절의 연산과 같음
- 크기가 섞인 프레임은 저장된 영상에서 빠진다는 것을 확인
- pan은 화면 폭 대부분이 바뀜, object는 상자 근처만, lighting은 23→24번 한 쌍만
- 없는 영상·영상이 아닌 파일·잘못된 크기·threshold는 거절하고 `outputs/`를 만들지 않음
