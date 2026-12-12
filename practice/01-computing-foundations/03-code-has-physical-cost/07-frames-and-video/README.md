# 한 장의 이미지와 연속된 영상은 다르다 — 실습

**1장 Computing Foundations · 모듈 3 코드는 추상적이지만, 비용은 물리적이다 · 4시수**

> 본문에서 "사진은 계산하면 끝날 수 있다. 영상은 새로운 사진이 계속 도착한다"를 배웠다.
> 실습에서는 **영상을 프레임 단위로 열고 읽고 닫으며 실패의 모양을 구별하고(Lab 1), 입력 FPS·처리 FPS·지연을 계산하고 측정해 서로 다른 숫자임을 확인하고(Lab 2), 매 프레임에 이미지 연산과 프레임 차분을 적용해 그 한계를 보고(Lab 3), 해상도별 메모리·시간 예산과 실제 카메라의 입력을 잰다(Lab 4).**

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. `VideoCapture`의 `isOpened`, `read`, `release`가 각각 무엇을 알려 주는지 설명하고, 파일 끝·열리지 않음·연결 끊김·빈 프레임을 구별해 처리하며 항상 자원을 해제하는 읽기 코드를 작성할 수 있다. (Lab 1)
2. 프레임이 시간 축 없는 (높이, 너비, 채널) 배열이라는 것, 파일 FPS·프레임 수가 메타데이터라는 것, 코덱이 픽셀 값을 바꾼다는 것을 보일 수 있다. `VideoWriter`가 실패를 알리지 않는 경우를 확인할 수 있다. (Lab 1, 3)
3. 입력 FPS, 처리 FPS, 처리 시간, 지연, 버퍼, 누락 프레임을 구별하고, 시각 기록에서 계산할 수 있다. (Lab 2)
4. 처리가 입력보다 느릴 때 버퍼 정책에 따라 처리 FPS는 같아도 지연·누락·메모리가 달라진다는 것을 계산으로 보일 수 있다. (Lab 2)
5. 프레임 차분의 결과가 카메라 움직임·조명 변화·잡음 때문에도 생긴다는 것을 보일 수 있다. (Lab 3)
6. 해상도별 비압축 데이터량과 처리 시간을 측정하고, 실제 카메라가 보고한 FPS와 측정 FPS를 비교하는 방법을 설명할 수 있다. (Lab 4)

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Foundation Lab (영상 입력과 프레임 처리 기초). Lab 2 `measure`, Lab 4는 측정 비교의 작은 Experiment |
| Runtime Profile | Linux/SBC (Raspberry Pi OS, Jetson Linux)의 Python 3.10+ 와 NumPy·OpenCV. Windows·macOS PC에서도 같게 동작한다 (카메라 제외) |
| 외부 패키지 | NumPy, OpenCV (`opencv-python`, 6차시부터). Lab 4의 CSI 카메라는 Raspberry Pi OS의 Picamera2 (선택) |
| 영상 | 본문의 예제 영상 대신 **코드로 만든 합성 영상**(`lab1-video-is-frames/sample_video.py`)을 쓴다. 본문과 같은 640×360, 12 FPS, 48프레임이다. 내려받을 파일과 저작권 문제가 없고, 무엇이 움직였는지 정확히 알아 프레임 차분을 검증할 수 있다. 실제 촬영 영상이 아니다 |
| 물리 장비 | Lab 4 `camera_probe.py`만 실제 카메라를 연다. **강사의 안내와 장비가 있을 때만** 실행한다. 프레임을 저장하거나 보내지 않고 숫자만 출력한다. 다른 사람이 화면에 들어오지 않게 한다 |
| 화면 | 창을 띄우지 않는다 (`cv2.imshow`를 쓰지 않는다, 본문 15절). 결과는 PNG·MP4 파일로 저장한다 |
| 학습자 코드 실행 | 점검기는 학습자의 **자기 파일**(`video_exercises.py`, `timing_exercises.py`)을 실제로 실행한다 |
| 정답 | 연습 파일의 정답 파일은 없다. 점검기와 테스트가 기대값을 확인한다 |
| 이전 차시 도구 재사용 | Lab 1·2 점검기는 모듈 3 · 1차시 Lab 2의 `exercise_checker.py`를, `sample_video.py`는 모듈 3 · 6차시 Lab 1의 `synthetic_scene.py`를 불러 쓴다. 이전 차시 파일은 바꾸지 않았다 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 01~08, 16절 복습 → **Lab 1** 영상 만들기, 예측, 연습 문제 | worksheet 1번, `video_exercises.py` |
| 2 | 본문 08~10, 19, 21절 복습 → **Lab 2** 예산·시뮬레이션·측정, 연습 문제 | worksheet 2번, `timing_exercises.py` |
| 3 | 본문 12~14, 20절 복습 → **Lab 3** 프레임 처리와 차분 | worksheet 3번 |
| 4 | 본문 11, 17, 18절 → **Lab 4** 예산과 카메라 → 본문 21~23절 정리 | worksheet 4·5번 |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 도구 |
| --- | --- | --- | --- |
| 1 | [`lab1-video-is-frames`](lab1-video-is-frames/) | 영상을 읽는 코드는 어떤 실패를 구별해야 하는가? | `sample_video.py`, `video_lab.py`, `check_video.py` |
| 2 | [`lab2-fps-and-latency`](lab2-fps-and-latency/) | 처리 FPS가 같아도 무엇이 다를 수 있는가? | `fps_lab.py`, `check_timing.py` |
| 3 | [`lab3-frame-pipeline`](lab3-frame-pipeline/) | 매 프레임 처리한 결과와 프레임 차이는 무엇을 말해 주지 않는가? | `frame_pipeline.py` |
| 4 | [`lab4-camera-and-budget`](lab4-camera-and-budget/) | 이 해상도로 이 FPS를 감당할 수 있는가? 카메라는 실제로 얼마나 자주 주는가? | `stream_cost.py`, `camera_probe.py` |

**Lab 1의 `python3 sample_video.py`를 가장 먼저 실행한다.** Lab 2·3은 그 영상을 쓴다. 기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다. `video_exercises.py`, `timing_exercises.py`와 worksheet를 제출한다. 영상(`assets/`)과 결과(`outputs/`)는 저장소에 올리지 않는다.

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| Python 3.10+ | `python3 --version` | 1~4 |
| NumPy, OpenCV | `python3 -c "import numpy, cv2; print(numpy.__version__, cv2.__version__)"` | 1~4 |
| OpenCV의 영상 백엔드 | `python3 -c "import cv2; print([l.strip() for l in cv2.getBuildInformation().splitlines() if 'FFMPEG' in l or 'GStreamer' in l])"` | 1~3 |
| 모듈 3 · 1차시, 6차시 폴더 | 같은 상위 폴더에 [`01-python-control-flow`](../01-python-control-flow/), [`06-image-is-matrix`](../06-image-is-matrix/)가 있는지 | 1, 2 |
| (선택) USB 웹캠 또는 Raspberry Pi Camera Module V2 + Picamera2 | 강사 안내 | 4 |

**검증한 버전:** Windows PC의 Python 3.12.16, NumPy 2.5.5, opencv-python 5.1.0.95 (FFmpeg 백엔드). Raspberry Pi OS·Jetson Linux, OpenCV 4.x, 실제 카메라(USB·CSI)에서는 아직 실행하지 않았다.

| 차이 | 영향 |
| --- | --- |
| OpenCV 빌드마다 다른 영상 백엔드·코덱 | `mp4v`로 쓰기가 실패하면 `python3 sample_video.py --codec MJPG`로 .avi를 만든다. 이때 Lab 2 `measure`, Lab 3 `process`에는 `--video ../lab1-video-is-frames/assets/sample_pan.avi`를, Lab 3 `difference`에는 `--codec MJPG`를 준다. Lab 1 5·6구역의 값이 다를 수 있다 |
| 장비에 따라 다른 값 | Lab 2 `measure`, Lab 3 `process`, Lab 4 `budget`의 시간. `simulate`와 `memory`는 계산이라 같다 |

`import cv2`가 실패하면 임의로 설치하지 말고 강사에게 알린다. Windows PC에서는 `python3` 대신 `python`을 쓴다([1장 README](../../README.md#windows에서-실행하기)).

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-video-is-frames -v` | 모든 테스트 OK |
| Lab 2 단위 테스트 | `python3 -m unittest discover -s lab2-fps-and-latency -v` | 모든 테스트 OK (약 1초 기다리는 테스트 포함) |
| Lab 3 단위 테스트 | `python3 -m unittest discover -s lab3-frame-pipeline -v` | 모든 테스트 OK |
| Lab 4 단위 테스트 | `python3 -m unittest discover -s lab4-camera-and-budget -v` | 모든 테스트 OK (카메라를 열지 않는다) |
| 영상 연습 점검 | `python3 lab1-video-is-frames/check_video.py` | 모두 통과, 종료 코드 0 |
| 시간 연습 점검 | `python3 lab2-fps-and-latency/check_timing.py` | 모두 통과, 종료 코드 0 |

단위 테스트는 영상을 임시 폴더에 직접 만들어 쓴다. `sample_video.py`를 실행하지 않아도, 학습자의 연습 파일이 비어 있어도 통과한다.

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01 사진과 영상, 교육용 모의 영상 | `sample_video.py`의 세 영상 |
| 02 프레임 순서와 시간, 12 FPS = 83.3 ms | Lab 1 3구역, `frame_interval_ms` |
| 03 프레임도 ndarray (360, 640, 3) | Lab 1 1구역 |
| 04 카메라가 이미지를 만드는 과정 | Lab 4 `camera_probe` |
| 05·06 VideoCapture, isOpened, read, release | Lab 1 2구역, `count_frames`, `FakeCapture` |
| 07 끝까지 읽기, 48프레임 | Lab 1 2-3, `count_frames`, Lab 3 `read_frames` |
| 08 FPS의 종류, CAP_PROP_FPS | Lab 1 3구역, Lab 2 `measure`, Lab 4 `camera_probe` |
| 09 30 FPS 카메라와 50 ms 처리 | Lab 2 `budget`, `simulate`, `serial_fps_limit` |
| 10 버퍼와 과거의 화면 | Lab 2 `simulate`의 세 정책 |
| 11 프레임 메모리와 초당 데이터량 | Lab 4 `memory`, `raw_rate_mib_per_second` |
| 12 크기 줄이기 | Lab 2 `measure --resize`, Lab 3 `process --resize`, Lab 4 `budget` |
| 13 매 프레임 이미지 연산 | Lab 3 `process` |
| 14 프레임 차분 | Lab 3 `difference` |
| 15 imshow와 waitKey | 사용하지 않음 (창 없이 파일로 저장). Lab 2 `measure --pace`가 "기다리기"를 대신 보여 준다 |
| 16 VideoWriter, 코덱, 컨테이너 | Lab 1 5·6구역, Lab 3 `edges.mp4` |
| 17 USB 웹캠과 Pi Camera V2 | Lab 4 `camera_probe --source usb / picamera2` |
| 18 Raspberry Pi와 Jetson | Lab 4 `budget` (그 장비에서 다시 잰다) |
| 19 FPS와 Latency | Lab 2 `simulate`, `latencies_ms` |
| 20 영상이 안 나올 때 | Lab 1 2·6구역, Lab 4 `camera_probe`의 진단 |
| 21 용어 구별 | worksheet 5번 Q2 |
| 22 개념 확인 | worksheet 5번 Q1 |

## 이전·다음 차시와의 연결

- **모듈 3 · 6차시**의 이미지 연산(흑백, 블러, Canny)을 매 프레임에 반복한다. 6차시 Lab 4의 "한 장의 시간"이 이번 Lab 2·4의 "초당 몇 장"이 된다.
- **모듈 3 · 4차시 Lab 1**의 `frame_bytes`가 Lab 4 `memory`의 계산과 같다.
- **다음 차시 ["포인터는 왜 위험하면서 강력한가"](../08-c-pointers/README.md)** 에서는 Lab 1 4-2처럼 두 이름이 같은 메모리를 가리키는 일을 C의 주소와 포인터로 직접 다룬다.
