# Lab 3 — 파이프라인: 흑백 → 잡음 완화 → 에지, 그리고 그 한계

**본문 07, 10, 14~18절 · Python + OpenCV · 1시수**

## 1단계: 본문 18절의 파이프라인 실행

```bash
python3 edge_pipeline.py run
python3 edge_pipeline.py run --blur 9 --low 50 --high 100
python3 edge_pipeline.py run --image 내사진.jpg      # 본인이 찍은 사진 (선택)
```

`outputs/`에 `00_source.png`, `01_gray.png`, `02_smooth.png`, `03_edges.png`를 저장하고, 단계마다 shape·dtype·바이트 수와 에지 픽셀 수를 출력한다. 출력의 `크기: 741 x 500, 채널: 3`은 본문 18절과 같다.

`--image`로 넘긴 파일은 믿지 않는 입력으로 다룬다. 20,000,000바이트 이하, 가로·세로 4096픽셀 이하만 받고, 이미지로 읽히지 않으면 거절한다. **얼굴 등 다른 사람이 알아볼 수 있는 사진은 쓰지 않는다.** `outputs/`는 저장소에 올리지 않는다.

## 2단계: 블러 크기와 Canny 기준값

```bash
python3 edge_pipeline.py sweep
```

블러 0·3·5·9와 Canny 기준값 세 쌍의 조합마다 에지 픽셀 수를 센다. `run`으로 몇 개의 조합을 직접 저장해 `03_edges.png`를 비교한다. 에지가 많을수록 잡음까지 경계로 잡고, 적을수록 가는 선과 작은 점을 놓친다. 에지 수만으로는 "좋은 설정"을 고를 수 없다.

## 3단계: 고정 기준값과 조명

```bash
python3 edge_pipeline.py lighting
```

같은 장면의 밝기를 0.6배, 1.0배, 1.4배로 바꾼 뒤 기준 125로 이진화한다(본문 10절). 기준 125는 어두우면 하늘까지 검정으로, 밝으면 땅까지 흰색으로 만든다. Otsu는 히스토그램을 보고 기준을 다시 고른다. Canny의 85/170도 고정값이라 어두우면 에지 수가 줄어든다.

## 4단계: 흑백이 버리는 것

```bash
python3 edge_pipeline.py color
```

빨간 차체와 초록 표지는 색 거리가 약 180인데 흑백에서는 둘 다 88이다. 어떤 기준값으로도 흑백에서 둘을 나눌 수 없다. `cv2.inRange`로 색 범위를 지정하면 나눌 수 있다.

## 5단계: 형태학 연산

```bash
python3 edge_pipeline.py morphology
python3 edge_pipeline.py morphology --kernel 9
```

빨간색 마스크에 점 잡음 2%를 넣고 Opening, Closing, Opening→Closing을 적용한다. "생긴 구멍"은 원래 흰색이었는데 검정이 된 픽셀, "바깥 흰 점"은 원래 검정이었는데 흰색이 된 픽셀이다. 커널을 키우면 잡음은 더 줄지만 차체 모서리처럼 원래 있던 모양도 함께 깎인다.

## 해석 질문

1. `03_edges.png`의 흰 선 중 "차"를 찾은 것은 어느 것인가? Canny 결과만으로 "차가 있다"고 말할 수 있는가? (본문 14절)
2. 터널 안에서 기준 125로 차선을 이진화하면 어떻게 될까? `lighting` 결과로 설명한다.
3. Opening을 쓰면 흰 덩어리는 1개가 되지만 "생긴 구멍"이 늘었다. 무엇을 기준으로 커널 크기를 정해야 하는가?

## Windows PC에서

`python3` 대신 `python`. 이 PC(opencv-python 5.1.0.95)에서 확인한 값:

- `run`: 에지 2,344픽셀 (0.63%), 배열 4개 합계 2,223,000바이트
- `sweep`: 블러 없음·50/100에서 3,123픽셀, 블러 9·150/300에서 176픽셀
- `lighting`: 기준 125의 흰 픽셀 비율 0.0% → 45.3% → 81.8%, Otsu 기준 71 → 119 → 166
- `morphology --kernel 5`: 잡음 마스크의 흰 덩어리 3,157개 → Opening 뒤 1개, 생긴 구멍 384 → Closing 뒤 2
- 한글 폴더 이름이 들어간 경로에서도 읽고 저장했다 (`np.fromfile` + `cv2.imdecode`, `cv2.imencode` + `tofile`)

## 검증

```bash
python3 -m unittest discover -s . -v
```

- 파일 4개 저장, 모든 단계가 (500, 741) uint8, 에지는 0과 255만
- 블러와 기준값이 클수록 에지가 줄어듦, 조명에 따른 고정 기준의 결과, 흑백 88 = 88
- 없는 파일, 이미지가 아닌 파일, 빈 파일, 너무 큰 파일, 잘못된 블러·기준값은 거절하고 `outputs/`를 만들지 않음
