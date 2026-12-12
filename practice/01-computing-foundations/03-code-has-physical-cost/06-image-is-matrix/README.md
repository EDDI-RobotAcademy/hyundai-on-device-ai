# 이미지는 결국 행렬이다 — 실습

**1장 Computing Foundations · 모듈 3 코드는 추상적이지만, 비용은 물리적이다 · 4시수**

> 본문에서 "우리가 보는 것은 사진이고, 컴퓨터가 다루는 것은 숫자다"를 배웠다.
> 실습에서는 **이미지 배열의 좌표·채널·자료형을 예측하고 다루고(Lab 1), 필터가 줄이는 것과 잃는 것을 원본과 비교해 숫자로 재고(Lab 2), 흑백 → 블러 → 에지 파이프라인과 고정 기준값·형태학 연산의 한계를 확인하고(Lab 3), 해상도에 따른 메모리와 처리 시간을 측정한다(Lab 4).**

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. 컬러 이미지의 shape (높이, 너비, 채널)과 dtype을 읽고, `image[y, x]`와 ROI 슬라이스로 원하는 영역을 정확히 자를 수 있다. ROI가 원본과 메모리를 공유한다는 것을 보일 수 있다. (Lab 1)
2. BGR과 RGB, 흑백 변환의 가중치를 설명하고, 색이 다른 두 물체가 흑백에서 같아지는 예를 보일 수 있다. (Lab 1, 3)
3. uint8의 순환과 포화를 구분하고, 포화 덧셈과 이진화를 NumPy로 작성할 수 있다. (Lab 1)
4. 평균·Gaussian·중앙값·bilateral 필터가 잡음, 경계, 작은 점, 가는 선에 주는 영향을 측정값으로 비교하고, 3×3 필터를 NumPy로 직접 계산할 수 있다. (Lab 2)
5. Canny 결과가 밝기 경계일 뿐 물체 인식이 아니라는 것, 고정 기준값이 조명에 따라 실패한다는 것, 형태학 연산의 커널 크기가 잡음과 모양을 함께 깎는다는 것을 보일 수 있다. (Lab 3)
6. 해상도별 배열 크기·중간 배열·파일 크기를 계산하고, 처리 시간을 측정해 "몇 배 커지면 몇 배 느려지는가"를 측정값으로 답할 수 있다. (Lab 4)

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Foundation Lab (이미지 배열과 기본 연산). Lab 2 `compare`와 Lab 4는 측정 비교의 작은 Experiment |
| Runtime Profile | Linux/SBC (Raspberry Pi OS, Jetson Linux)의 Python 3.10+ 와 NumPy·OpenCV. Windows·macOS PC에서도 같게 동작한다 |
| 외부 패키지 | NumPy, **OpenCV (`opencv-python`)** (이번 차시부터). 아래 "준비 사항"의 버전에서 검증했다. 설치는 강사 안내에 따른다 |
| 이미지 | 본문의 사진(scikit-image 예제) 대신 **코드로 그린 합성 장면**(`lab1-pixels-and-arrays/synthetic_scene.py`)을 쓴다. 내려받을 파일과 저작권 문제가 없고, 잡음 없는 원본을 알아서 필터의 효과를 숫자로 잴 수 있다. 가로·세로는 본문과 같은 741×500이다. 실제 카메라 사진이 아니다 |
| 본인 사진 | Lab 3 `--image`로 본인이 찍은 사진을 쓸 수 있다. 파일 크기와 가로·세로를 제한한다. **다른 사람이 알아볼 수 있는 얼굴·차량 번호판 등이 있는 사진은 쓰지 않는다** |
| 물리 장비 구동 | 없음. 카메라를 쓰지 않는다 (다음 차시에서 다룬다) |
| 화면 | 창을 띄우지 않고 PNG 파일로 저장한다 (`cv2.imshow`를 쓰지 않는다). 모니터 없는 장비에서도 실행된다 |
| 학습자 코드 실행 | 점검기는 학습자의 **자기 파일**(`pixel_exercises.py`, `filter_exercises.py`)을 실제로 실행한다(`python3 파일.py`와 같다). 다른 사람이 보낸 파일을 넣지 않는다 |
| 정답 | 연습 파일의 정답 파일은 없다. 점검기와 테스트가 기대값을 확인한다 |
| 이전 차시 도구 재사용 | Lab 1·2 점검기는 모듈 3 · 1차시 Lab 2의 `exercise_checker.py`를 불러 쓴다. Lab 2~4는 Lab 1의 `synthetic_scene.py`를 불러 쓴다. 이전 차시 파일은 바꾸지 않았다 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 02~10절 복습 → **Lab 1** 배열 예측, 연습 문제 | worksheet 1번, `pixel_exercises.py` |
| 2 | 본문 11~15절 복습 → **Lab 2** 필터 비교, 연습 문제 | worksheet 2번, `filter_exercises.py` |
| 3 | 본문 14~18절 복습 → **Lab 3** 파이프라인과 한계 | worksheet 3번 |
| 4 | 본문 19절 → **Lab 4** 메모리와 시간 측정 → 본문 20~22절 정리 | worksheet 4·5번 |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 도구 |
| --- | --- | --- | --- |
| 1 | [`lab1-pixels-and-arrays`](lab1-pixels-and-arrays/) | 사진 한 장은 어떤 숫자 배열이고, 좌표·채널·자료형을 잘못 읽으면 무엇이 틀리는가? | `pixel_lab.py`, `check_pixels.py` |
| 2 | [`lab2-filters`](lab2-filters/) | 필터는 무엇을 줄이고 무엇을 잃는가? | `filter_lab.py`, `check_filters.py` |
| 3 | [`lab3-pipeline`](lab3-pipeline/) | 흑백 → 블러 → 에지 파이프라인은 무엇을 남기고, 어디서 실패하는가? | `edge_pipeline.py` |
| 4 | [`lab4-image-cost`](lab4-image-cost/) | 이미지 한 장은 메모리와 시간을 얼마나 쓰는가? | `image_cost.py` |

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다. `pixel_exercises.py`, `filter_exercises.py`와 worksheet를 제출한다. 결과 그림(`outputs/`)은 저장소에 올리지 않는다.

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| Python 3.10+ | `python3 --version` | 1~4 |
| NumPy, OpenCV | `python3 -c "import numpy, cv2; print(numpy.__version__, cv2.__version__)"` | 1~4 |
| 그림 보기 (파일 탐색기, VS Code, 이미지 뷰어) | — | 1~3 |
| 모듈 3 · 1차시 폴더 [`01-python-control-flow`](../01-python-control-flow/) | 같은 상위 폴더에 있는지 확인 | 1, 2 |

**검증한 버전:** Windows PC의 Python 3.12.16, NumPy 2.5.5, **opencv-python 5.1.0.95** (`cv2.__version__` 5.1.0, PyPI에서 설치). Raspberry Pi OS·Jetson Linux와 OpenCV 4.x에서는 아직 실행하지 않았다.

| 버전 차이 | 영향 |
| --- | --- |
| OpenCV 4.x (본문의 버전) | `cv2.calcHist`의 결과가 본문처럼 `(256, 1)`일 수 있다. Lab 1 7-1의 기대값 `(256,)`과 다르게 나올 수 있다 (실행하지 않았다) |
| `opencv-python-headless` | 창을 띄우는 기능만 없다. 이 실습은 창을 쓰지 않으므로 같게 동작할 것으로 보이나 실행하지 않았다 |
| 장비에 따라 다른 값 | Lab 2·4의 시간. 오차·경계·흰 점 등 시간이 아닌 값은 시드가 고정되어 같은 버전에서는 같아야 한다 |

`import cv2`가 `ModuleNotFoundError`로 끝나면 패키지가 설치되지 않은 것이다. 임의로 설치하지 말고 강사에게 알린다. Windows PC에서는 `python3` 대신 `python`을 쓴다([1장 README](../../README.md#windows에서-실행하기)).

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-pixels-and-arrays -v` | 모든 테스트 OK |
| Lab 2 단위 테스트 | `python3 -m unittest discover -s lab2-filters -v` | 모든 테스트 OK |
| Lab 3 단위 테스트 | `python3 -m unittest discover -s lab3-pipeline -v` | 모든 테스트 OK |
| Lab 4 단위 테스트 | `python3 -m unittest discover -s lab4-image-cost -v` | 모든 테스트 OK (측정 포함) |
| 배열 연습 점검 | `python3 lab1-pixels-and-arrays/check_pixels.py` | 모두 통과, 종료 코드 0 |
| 필터 연습 점검 | `python3 lab2-filters/check_filters.py` | 모두 통과, 종료 코드 0 |

단위 테스트는 도구 자체를 검증한다. 학습자의 연습 파일이 비어 있어도 통과한다.

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01 사진 → 흑백 → 블러 → 에지 | Lab 3 `run` |
| 02 픽셀과 0~255, 1920×1080 | Lab 1 1구역 (1-5) |
| 03 ndarray (500, 741, 3) uint8 | Lab 1 1구역, 합성 장면 |
| 04 BGR과 RGB | Lab 1 3구역, `swap_red_blue`, `save` |
| 05 `image[y, x]`와 ROI | Lab 1 2구역, `crop_region` |
| 06 크기 바꾸기 | Lab 1 5구역, Lab 4 `timing` |
| 07 흑백은 가중 평균 | Lab 1 4구역, Lab 3 `color` |
| 08 히스토그램 | Lab 1 7구역 |
| 09 uint8 덧셈 | Lab 1 6구역, `brighten`, `horizontal_gradient` |
| 10 이진화 | Lab 1 7구역, `bright_mask`, Lab 3 `lighting` |
| 11 3×3 평균 | Lab 2 `kernel`, `mean_filter_3x3` |
| 12 Gaussian | Lab 2 `compare` |
| 13 Median, Bilateral | Lab 2 `compare`, `median_filter_3x3` |
| 14 Sobel, Canny | Lab 3 `run`, `sweep`, `horizontal_gradient` |
| 15 형태학 연산 | Lab 3 `morphology`, `erode_3x3` |
| 16 사람 사진에 같은 처리 | Lab 3 `--image` (본인 사진, 다른 사람이 알아볼 수 있는 사진은 쓰지 않는다) |
| 17·18 파이프라인과 전체 코드 | Lab 3 `run` |
| 19 Pi/Jetson의 메모리, 측정 | Lab 4 |
| 20 흔한 오해 | worksheet 5번 Q2 |
| 21 개념 확인 | worksheet 5번 Q1 |

## 이전·다음 차시와의 연결

- **모듈 3 · 4차시 Lab 1**의 `frame_bytes`(가로 × 세로 × 채널 × 바이트)가 Lab 4 `memory`의 표와 같다.
- **모듈 3 · 5차시**의 히트맵은 숫자 표를 색으로 그렸다. 이번에는 반대로 이미지(숫자 표)를 자르고 더하고 필터링했다.
- **다음 차시 ["한 장의 이미지와 연속된 영상은 다르다"](../07-frames-and-video/README.md)** 에서는 카메라가 계속 만드는 프레임을 다룬다. Lab 4에서 잰 한 장의 처리 시간이 "초당 몇 장을 감당할 수 있는가"의 출발점이다.
