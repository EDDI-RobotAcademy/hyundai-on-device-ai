# Lab 1 — 영상은 프레임의 나열이다: VideoCapture, read, release

**본문 01~08, 16, 20절 · Python + OpenCV · 1시수**

## 0단계: 실습 영상 만들기

```bash
python3 sample_video.py                 # assets/ 에 sample_pan.mp4, sample_object.mp4, sample_lighting.mp4
python3 sample_video.py --codec MJPG    # .mp4가 만들어지지 않는 장비에서 (.avi)
```

본문의 예제 영상과 같은 **640×360, 12 FPS, 48프레임**이다. 모듈 3 · 6차시의 합성 장면으로 만든다.

| 영상 | 카메라 | 장면 | Lab 3에서 확인할 것 |
| --- | --- | --- | --- |
| `sample_pan.mp4` | 프레임마다 오른쪽으로 10픽셀 이동 | 아무것도 움직이지 않음 | 물체가 안 움직여도 프레임 차이가 크다 |
| `sample_object.mp4` | 고정 | 검정 상자가 하늘을 가로질러 이동 | 차이가 상자 근처에만 생긴다 |
| `sample_lighting.mp4` | 고정 | 24번 프레임부터 전체가 어두워짐 | 움직임 없이 한 쌍만 크게 바뀐다 |

모든 프레임에 작은 센서 잡음을 넣었다. 실제 촬영 영상이 아니므로 움직임의 속도를 재는 근거로 쓰지 않는다 (본문 01절의 "교육용 모의 영상"과 같다). `assets/`는 저장소에 올리지 않는다.

## 1단계: 결과 예측하기

```bash
python3 video_lab.py predict --section 2
python3 video_lab.py reveal --section 2
```

`?` 줄의 값(또는 오류 이름)을 worksheet 1번에 먼저 적고 확인한다. 6개 구역, 29개 코드.

| 구역 | 내용 | 꼭 볼 것 |
| --- | --- | --- |
| 1 | 프레임도 배열 | 1-4 `frame.ndim`은 3: 시간 축이 없다. 1-5 쌓아야 (48, 360, 640, 3) |
| 2 | isOpened, read, release | 2-1/2-2 없는 파일도 `VideoCapture`는 만들어진다. `read()`는 오류 없이 `(False, None)`. 2-4 파일 끝도 같은 모양 |
| 3 | FPS 정보 | 3-2 `CAP_PROP_FRAME_COUNT`는 `48.0` (float). 3-5 11번 프레임의 시각 916.7 ms |
| 4 | 새 배열 | 4-2 `saved = first`는 복사가 아니다 |
| 5 | 압축 | 5-1 파일은 배열의 약 1/400 크기. 5-2 쓴 값과 읽은 값이 다르다 (손실 압축) |
| 6 | VideoWriter의 함정 | 6-2~6-4 크기·순서·채널이 다른 프레임을 쓰면 **오류 없이** 열리지 않는 파일이 생긴다 |

6구역을 실행하면 FFmpeg의 `Failed to write frame` 같은 경고가 터미널에 나온다. 결과가 False인 이유를 알려 주는 단서다.

## 2단계: 연습 문제

`video_exercises.py`의 함수 4개를 작성한다. 점검기는 실제 영상 대신 `fake_capture.FakeCapture`를 넘긴다. 이 가짜 입력은 `cv2.VideoCapture`와 같은 세 메서드를 갖고, "파일 끝", "연결 끊김", "ok인데 프레임 없음", "열리지 않음"을 정확히 재현한다.

| 함수 | 할 일 | 점검기가 잡는 흔한 실수 |
| --- | --- | --- |
| `frame_interval_ms` | 1000 ÷ fps, 소수 셋째 자리 | 초 단위로 돌려줌, 0 FPS를 받아들임 |
| `raw_rate_mib_per_second` | 가로 × 세로 × 3 × fps ÷ 1024² | 1000²로 나눔, 채널 3을 빼먹음 |
| `count_frames` | 끝·끊김·max_frames까지 센다 | **release를 잊음**, max_frames를 넘어 하나 더 읽음, ok인데 None인 프레임을 셈, 열리지 않은 입력을 0으로 돌려줌 |
| `keep_every_nth` | 0, step, 2×step… 번 프레임 | 1번부터 셈, 다 모았는데 계속 읽음, release를 잊음 |

```bash
python3 check_video.py
```

"인자 다름"이 나오면 반환값은 맞지만 가짜 입력을 **어디까지 읽었는지, release했는지**가 기대와 다른 것이다.

## 해석 질문

1. 2-2와 2-4는 모두 `(False, None)`이다. 파일 끝과 "파일이 없음"을 프로그램은 어떻게 구별해야 하는가?
2. 3-2의 프레임 수는 왜 float일까? `range(cap.get(...))`처럼 쓰면 어떻게 되는가?
3. 6-2에서 OpenCV는 예외를 내지 않았다. 녹화 프로그램이 "녹화 성공"을 보고하려면 무엇을 확인해야 하는가?

## Windows PC에서

`python3` 대신 `python`. 이 PC(Python 3.12.16, NumPy 2.5.5, opencv-python 5.1.0.95, FFmpeg 백엔드)에서 `reveal`의 결과를 확인했다. 본문 03, 07, 08절의 (360, 640, 3), 48, 12.0, 4.0과 같았다.

- `mp4v`(.mp4)와 `MJPG`(.avi)로 쓰고 다시 읽을 수 있었다. 같은 48프레임이 mp4v로 80,858바이트, MJPG로 419,294바이트였다.
- 5-2: 첫 프레임을 쓰고 다시 읽으면 픽셀 값이 최대 91, 평균 2.69 달라졌다.
- 다른 OpenCV 빌드(Raspberry Pi OS의 apt 패키지, Jetson 등)에서는 쓸 수 있는 코덱과 6구역의 결과가 다를 수 있다. 그 장비에서는 실행하지 않았다.

## 검증

```bash
python3 -m unittest discover -s . -v
```

- 세 영상이 640×360, 12 FPS, 48프레임. pan은 정확히 10픽셀 이동, object는 상자 근처만, lighting은 24번에서만 바뀜
- 가짜 입력이 실제 `cv2.VideoCapture`와 같은 모양으로 답함 (파일 끝, 해제 뒤, 없는 파일)
- 29개 코드가 오류 없이 실행되고 본문 03, 07, 08절과 같음
- **점검기:** 맞는 구현은 모두 통과하고 실제 영상에서도 48을 셈. 시작 파일은 "아직", 위 표의 실수를 모두 잡음
