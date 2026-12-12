# Lab 4 — 이미지 한 장의 비용: 메모리와 시간

**본문 19절 · Python + OpenCV · 1시수**

## 1단계: 메모리

```bash
python3 image_cost.py memory
```

| 출력 | 확인할 것 |
| --- | --- |
| 해상도별 표 | 본문 19절의 0.88, 2.64, 5.93 MiB. 가로 × 세로 × 3 × 1바이트 |
| 중간 배열 | 1280x720 한 장을 처리하는 동안 생기는 배열. Sobel(int16)은 2배, float32로 정규화하면 4배 |
| 파일 크기 | PNG와 JPEG는 파일이 작지만 읽으면 다시 원래 크기의 배열이 된다. 무작위 픽셀은 PNG로도 줄지 않는다 |

## 2단계: 시간

```bash
python3 image_cost.py timing
python3 image_cost.py timing --threads 1
python3 image_cost.py timing --sizes 320x240,640x480 --repeats 50
```

해상도별로 흑백 변환, Gaussian, median, bilateral, Canny의 시간을 잰다. 첫 호출은 빼고, 여러 번 잰 값의 중앙값을 쓴다. 마지막에 "픽셀이 N배일 때 시간은 몇 배인가"를 보여 준다. `--threads`는 OpenCV가 쓰는 스레드 수를 바꾸고, 측정이 끝나면 원래대로 돌려놓는다.

worksheet 4번에 기본 실행과 `--threads 1`의 결과를 옮기고 비교한다.

## 해석 질문

1. 1920x1080에서 bilateral 9가 몇 ms였는가? 초당 30장(한 장에 33 ms)을 처리해야 한다면 이 단계만으로 몇 %를 쓰는가? 스레드 1개일 때는?
2. 픽셀이 6.75배인데 시간 배수가 6.75와 다른 단계가 있다. 왜 그럴 수 있는가? (캐시, 스레드 분할, 고정 비용)
3. Raspberry Pi에서는 이 숫자가 어떻게 될까? 짐작이 아니라 측정하려면 무엇을 해야 하는가?

## Windows PC에서

`python3` 대신 `python`. 이 PC(Ryzen 7 9800X3D, Windows 11, opencv-python 5.1.0.95, 기본 스레드 16)에서 한 번 실행한 값이다. **Raspberry Pi나 Jetson의 값이 아니다.**

| 1920x1080 | 기본 스레드 (16) | 스레드 1 |
| --- | --- | --- |
| cvtColor gray | 0.301 ms | 0.328 ms |
| Gaussian 5x5 | 0.372 ms | 0.835 ms |
| median 5 | 2.381 ms | 2.385 ms |
| bilateral 9 | 4.068 ms | 26.126 ms |
| Canny 85/170 | 1.303 ms | 1.882 ms |

- bilateral은 스레드 1개에서 약 6배 느려졌고, median은 거의 같았다.
- 640x480 → 1920x1080(픽셀 6.75배)에서 cvtColor와 Gaussian의 시간은 약 20배가 되었다. 작은 이미지가 캐시 안에 들어가 특히 빨랐기 때문으로 보인다 (원인을 따로 측정하지는 않았다).
- 값은 실행할 때마다 조금씩 다르다. 결론에는 여러 번 실행한 결과를 쓴다.

## 검증

```bash
python3 -m unittest discover -s . -v
```

- 본문 19절의 0.88, 2.64, 5.93 MiB
- 모든 해상도·단계를 측정, 스레드 수를 바꾼 뒤 원래대로 돌려놓음
- 잘못된 크기·반복 수·스레드 수는 거절 (종료 코드 2)
- 시간 값의 크기는 장비마다 다르므로 테스트하지 않는다
