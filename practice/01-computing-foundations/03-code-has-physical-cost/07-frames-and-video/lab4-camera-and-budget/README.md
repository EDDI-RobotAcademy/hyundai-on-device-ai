# Lab 4 — 영상의 예산, 그리고 실제 카메라

**본문 04, 11, 12, 17~20절 · Python + OpenCV (+ Picamera2) · 1시수**

## 1단계: 메모리 (본문 11절)

```bash
python3 stream_cost.py memory
python3 stream_cost.py memory --fps 60 --buffer 30
```

본문 11절의 표(0.88 / 2.64 / 5.93 MiB, 26.4 / 79.1 / 178.0 MiB/s)와 대기 버퍼가 차지하는 메모리를 계산한다.

## 2단계: 해상도별 시간 예산

```bash
python3 stream_cost.py budget
python3 stream_cost.py budget --threads 1
python3 stream_cost.py budget --fps 60 --sizes 640x360,1920x1080
```

해상도마다 한 프레임의 흑백 → 블러 → Canny 시간을 재고, 프레임 간격(30 FPS면 33.3 ms) 중 몇 %를 쓰는지 본다. 카메라 읽기·디코딩·추론·전송은 들어 있지 않다.

## 3단계: 실제 카메라 (장비와 강사의 안내가 있을 때만)

```bash
python3 camera_probe.py --source usb --index 0                 # USB 웹캠
python3 camera_probe.py --source picamera2                     # Raspberry Pi Camera Module V2 (CSI)
python3 camera_probe.py --source usb --width 1280 --height 720 --frames 120
```

| 출력 | 확인할 것 |
| --- | --- |
| 열림 | False면 진단에 따라 장치 번호·연결·권한·다른 프로그램을 확인한다 (본문 20절) |
| 장치가 보고한 FPS | `CAP_PROP_FPS`. 0이면 장치가 알려 주지 않은 것이다 |
| 프레임 shape | 요청한 크기와 같은가? 채널은 3개인가? |
| read() 간격, 측정 FPS | 보고한 FPS와 같은가? 첫 몇 장의 간격이 유난히 짧은가? (버퍼에 쌓여 있던 프레임, 본문 10절) |

- 이 도구는 프레임을 **저장하거나 보내지 않는다.** 숫자만 출력한다. 그래도 카메라는 주변을 찍는다. 다른 사람이 화면에 들어오지 않게 한다.
- Raspberry Pi CSI 카메라는 `VideoCapture(0)`으로 열린다고 가정하지 않는다 (본문 17절). `picamera2`는 Raspberry Pi OS의 `python3-picamera2` 패키지가 필요하다. 임의로 설치하지 말고 강사에게 확인한다.
- `read()`가 오래 멈추면 Ctrl+C로 끝낸다. 이 도구는 시간 제한을 걸지 않는다.

## 해석 질문

1. 1920x1080에서 처리만 해도 간격의 몇 %를 쓰는가? 같은 장비에서 객체 탐지 모델이 한 장에 40 ms 걸린다면 몇 FPS를 기대할 수 있는가? (Lab 2 `simulate`로 지연도 계산한다)
2. 카메라가 보고한 FPS와 측정 FPS가 다르다면, 어느 값을 시스템 설계에 써야 하는가?
3. Raspberry Pi와 Jetson의 "빠르기"를 비교하려면 무엇을 같게 맞춰야 하는가? (본문 18절)

## Windows PC에서

`python3` 대신 `python`. 이 PC(Ryzen 7 9800X3D, Windows 11, opencv-python 5.1.0.95, 기본 스레드 16)에서 `budget`을 한 번 실행한 값이다. **Raspberry Pi·Jetson의 값이 아니다.**

| 해상도 | 처리 (기본 스레드) | 간격 중 사용 | 처리 (스레드 1) |
| --- | --- | --- | --- |
| 320x180 | 0.054 ms | 0.2% | 0.109 ms |
| 640x360 | 0.274 ms | 0.8% | 0.404 ms |
| 1280x720 | 1.074 ms | 3.2% | 1.656 ms |
| 1920x1080 | 2.027 ms | 6.1% | 3.409 ms |

`camera_probe.py`는 이 PC에서 **실제 카메라로 실행하지 않았다** (USB·CSI 모두). 가짜 입력(`FakeCapture`)과 가짜 시계로 측정·진단·해제 동작만 검증했다. 이 PC에는 `picamera2`가 없어 `--source picamera2`는 카메라를 건드리기 전에 "카메라 오류"로 끝나는 것을 확인했다.

## 검증

```bash
python3 -m unittest discover -s . -v
```

- `memory`: 본문 11절의 표
- `budget`: 해상도마다 측정, 스레드 수를 원래대로 돌려놓음, 잘못된 크기·반복·스레드는 거절
- `camera_probe`: 간격과 측정 FPS(가짜 시계 40 ms → 25 FPS), 열리지 않음·끊김·빈 프레임·크기 변화·채널 수를 서로 다른 진단으로 알림, 어떤 경우에도 release, 잘못된 옵션이면 카메라를 열지 않음
