# Lab 2 — 입력 FPS, 처리 FPS, 지연은 다른 숫자다

**본문 08~10, 19, 21, 22절 · Python + OpenCV · 1시수**

## 1단계: 예산 계산 (본문 22절)

```bash
python3 fps_lab.py budget                       # 30 FPS 카메라, 한 장 50 ms
python3 fps_lab.py budget --processing-ms 20
```

worksheet 2번에 먼저 손으로 계산한다: 프레임 간격, 직렬 처리 상한, 1초에 남는 프레임 수.

## 2단계: 버퍼 정책 시뮬레이션

```bash
python3 fps_lab.py simulate
python3 fps_lab.py simulate --seconds 10 --queue-size 1
python3 fps_lab.py simulate --processing-ms 30
```

카메라와 처리기를 시간 순서대로 **계산**한다 (실제로 기다리지 않으므로 바로 끝난다). 처리기는 하나이고, 한 장 처리 시간은 일정하다고 가정한다.

| 정책 | 대기 줄이 차면 | 실제로 비슷한 것 |
| --- | --- | --- |
| `queue` | 차지 않는다 (끝없이 줄을 선다) | 모든 프레임을 리스트에 쌓아 두고 차례로 처리 |
| `drop-new` | 새로 온 프레임을 버린다 | 고정 크기 버퍼가 꽉 차면 새 프레임을 받지 않는 장치 |
| `drop-oldest` | 가장 오래 기다린 프레임을 버린다 | `--queue-size 1`이면 "항상 최신 프레임만" |

| 열 | 의미 |
| --- | --- |
| 처리 FPS | 촬영하는 동안 처리를 끝낸 프레임 수 ÷ 촬영 시간 |
| 지연 중앙·마지막 | 촬영된 순간부터 처리가 끝날 때까지 (본문 19절의 Latency) |
| 최대 대기, 대기 메모리 | 줄에 가장 많이 서 있던 프레임 수 × 한 장 크기 |
| 모두 끝난 시각 | 촬영이 끝난 뒤에도 줄에 남은 프레임을 처리하느라 걸린 시간 |

## 3단계: 실제 영상에서 처리 FPS 재기

```bash
python3 fps_lab.py measure
python3 fps_lab.py measure --resize 320x180
python3 fps_lab.py measure --pace          # 파일 FPS(12)에 맞춰 기다리며 처리: 약 4초 걸린다
```

Lab 1의 `sample_pan.mp4`를 읽고 프레임마다 흑백 → 블러 → Canny를 적용한다. 파일 FPS(12)와 처리 FPS가 얼마나 다른지 본다.

## 4단계: 연습 문제

`timing_exercises.py`의 함수 4개를 작성한다. 시각은 모두 정수 ms다.

| 함수 | 할 일 | 점검기가 잡는 흔한 실수 |
| --- | --- | --- |
| `serial_fps_limit` | 1000 ÷ 처리 ms, 소수 첫째 자리 | 반올림하지 않음, 0 ms를 받아들임 |
| `measured_fps` | (n−1) ÷ (마지막 − 처음) | n ÷ 시간 (간격은 n−1개), 같은 시각·거꾸로 된 시각을 받아들임, 시각 하나 |
| `latencies_ms` | 보인 시각 − 촬영 시각 | 부호 반대, 길이가 다른 기록, 촬영보다 먼저 보인 기록을 받아들임 |
| `dropped_frames` | 처리 기록에 없는 번호 | 0번을 빠뜨림, 중복·범위 밖 번호를 받아들임, **받은 리스트를 바꿈** |

```bash
python3 check_timing.py
```

## 해석 질문

1. `simulate`에서 세 정책의 처리 FPS는 모두 20.0이다. 그런데 사람이 화면을 보며 로봇을 멈춰야 한다면 어느 정책을 고르겠는가? 지연 숫자로 답한다.
2. `queue` 정책으로 10초를 촬영하면 대기 메모리가 몇 MiB가 되는가? 1시간이면?
3. `measure`의 처리 FPS는 수백~수천인데 `--pace`를 주면 12가 된다. "이 프로그램은 12 FPS다"라는 말은 무엇을 뜻할 수 있는가?

## Windows PC에서

`python3` 대신 `python`. 이 PC(Ryzen 7 9800X3D, opencv-python 5.1.0.95)에서 확인한 값:

- `simulate` (30 FPS, 50 ms, 3초, queue-size 4): 세 정책 모두 처리 FPS 20.0. `queue`는 90장을 모두 처리했지만 마지막 지연 1,533 ms, 대기 30장 (26.4 MiB), 촬영이 끝나고 1.5초 뒤인 4.50 s에야 끝났다. `drop-new`·`drop-oldest`는 26장을 버리고 마지막 지연 233 ms
- `simulate --seconds 10 --queue-size 1`: `queue` 마지막 지연 5,033 ms (대기 100장, 87.9 MiB), `drop-oldest` 83 ms
- `measure`: 한 장 읽기 중앙값 0.146 ms, 처리 0.297 ms → 처리 FPS 약 1,656. `--pace`에서는 4.000 s, 12.0 FPS
- `measure`의 시간은 실행할 때마다 달라진다. `simulate`의 숫자는 계산이므로 어느 장비에서나 같다

## 검증

```bash
python3 -m unittest discover -s . -v
```

- `budget`: 본문 22절의 20 FPS, 1초에 10장이 남음
- 시뮬레이션: 처리가 빠르면 지연은 처리 시간뿐, `queue`는 모든 프레임을 순서대로 처리하지만 지연이 계속 늘어남 (마지막 1,533 ms를 손 계산과 비교), drop 정책은 지연이 (queue-size + 1) × 처리 시간 이하, 버린 프레임 번호
- `measure`: 모든 프레임을 읽음, `--pace`는 파일 FPS만큼 기다림, 없는 파일·영상이 아닌 파일은 거절
- **점검기:** 맞는 구현은 모두 통과, 시작 파일은 "아직", 위 표의 실수를 모두 잡음 (받은 리스트를 바꾸면 "인자 다름")
