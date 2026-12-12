# Lab 4 — 신호를 보냈는데 콜백은 언제 실행되는가

**본문 14, 18~20, 22절 · Python · 1시수**

`Ctrl+C`를 누르면 무슨 일이 생기는가? 키보드는 하드웨어 IRQ를 만들고, 커널의 입력·터미널 계층이 그것을 "Ctrl+C"로 해석해 포그라운드 프로세스 그룹에 **SIGINT 신호**를 보낸다. **SIGINT는 IRQ가 아니라 소프트웨어 통지다**(본문 18절). 그리고 Python의 신호 처리기는 신호가 도착한 순간이 아니라 **메인 스레드의 인터프리터가 확인할 수 있는 시점**에 실행된다. GPIO 이벤트 콜백(본문 14절)도 같은 원리다: Python 콜백은 IRQ 문맥에서 실행되지 않는다.

`signal_delivery.py measure`는 보조 스레드가 메인 스레드에 SIGINT를 보내고, 처리기가 실행되기까지의 지연을 잰다.

| 메인 스레드가 하던 일 | 예상 |
| --- | --- |
| `sleep` (커널 안에서 기다림) | 신호가 기다림을 깨운다 → 곧바로 실행 |
| `python_loop` (순수 Python 반복) | 다음 확인 지점에서 곧 실행 |
| `c_call` (하나의 긴 C 함수: OpenSSL `pbkdf2_hmac`) | **C 함수가 끝날 때까지 미뤄진다** |

`c_call`의 함수는 실행 중 GIL을 놓으므로 신호를 보내는 스레드는 제때 실행된다. 늦어지는 것은 처리기뿐이다. 처리기는 측정이 끝나면 원래대로 되돌린다.

## 1단계: 예측

| 메인 스레드 | 신호를 보낸 시각 (ms) | 처리기가 실행된 시각 (ms) | 지연 (ms) |
| --- | --- | --- | --- |
| `sleep` | 300 | | |
| `python_loop` | 300 | | |
| `c_call` | 300 | | |

## 2단계: 측정

```bash
python3 signal_delivery.py measure
python3 signal_delivery.py measure --work-seconds 3
```

`c_call`의 지연이 "작업 시간 − 보낸 시각"과 거의 같은지 본다.

## 3단계: 직접 Ctrl+C

```bash
python3 signal_delivery.py wait --seconds 20
```

20초 안에 `Ctrl+C`를 누른다. 프로그램은 끝나지 않고 처리기만 실행된다. 같은 터미널에서 `sleep 30`을 실행하고 `Ctrl+C`를 누르면 `sleep`은 기본 처리(종료)를 따른다. 처리기를 등록했는지에 따라 같은 신호의 결과가 다르다.

신호를 보내는 다른 방법(Linux):

```bash
python3 signal_delivery.py wait --seconds 30 &
kill -INT %1          # 키보드 없이 같은 신호를 보낸다: IRQ와 무관한 경로
```

## 해석 질문

1. 버튼을 누르면 Python 콜백에서 모터를 멈추는 프로그램이 있다. 메인 스레드가 그 순간 OpenCV의 긴 함수를 실행 중이면 콜백은 언제 실행되는가? 안전과 관련된 정지 기능을 이런 구조에 맡겨도 되는가?
2. 본문 19절의 지연 사슬(장치 사건 → 인터럽트 → 데이터 준비 → 스레드 실행 기회 → 앱 처리 → 화면)에서 이 Lab의 `c_call` 지연은 어느 구간에 해당하는가?
3. IRQ, Signal, System Call, Context Switch를 이번 차시 실습 중 하나씩 짝지어 설명한다 (본문 18절).

## Windows PC에서

`python3` 대신 `python`. Windows에는 `pthread_kill`이 없어 `signal.raise_signal`을 쓴다. C 런타임의 SIGINT 처리기를 거쳐 메인 스레드의 Python 처리기가 실행된다. Windows의 `Ctrl+C`는 콘솔 제어 이벤트로 시작해 C 런타임이 SIGINT로 바꿔 준다. 경로는 Linux와 다르지만 "Python 처리기는 인터프리터가 확인할 때 실행된다"는 결과는 같다. `kill -INT`는 없다.

이 PC(Windows 11, Python 3.12)에서 본 값:

| 작업 시간 | `sleep` 지연 | `python_loop` 지연 | `c_call` 지연 |
| --- | --- | --- | --- |
| 1초 (신호 약 300 ms) | 0.07 ms | 0.02 ms | 566.9 ms (처리 시각 867 ms = C 함수가 끝난 때) |
| 0.5초 (신호 약 150 ms) | 0.08 ms | 0.02 ms | 350.5 ms |

처음 만든 버전은 `c_call`로 `sum(range(N))`을 썼다. 그런데 이 함수는 GIL을 쥔 채 돌아서 **신호를 보내는 스레드조차 실행되지 못했고**, 보낸 시각과 처리 시각이 둘 다 작업 끝으로 밀렸다. 측정 대상(처리기 지연)과 다른 것(송신 지연)을 재고 있었던 것이다. 그래서 GIL을 놓는 `pbkdf2_hmac`으로 바꿨다.

## 검증

```bash
python3 -m unittest discover -s . -v
```

- `sleep`, `python_loop`: 지연 100 ms 미만
- `c_call`: 지연이 작업 시간의 30% 이상, 처리 시각이 C 함수가 끝난 뒤(작업 시간의 80% 이상)
- 측정 후 원래 SIGINT 처리기로 되돌림, 신호가 오지 않으면 오류로 보고
- 범위 밖 작업 시간·대기 시간 거부
