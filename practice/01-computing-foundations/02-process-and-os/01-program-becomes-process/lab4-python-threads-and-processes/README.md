# Lab 4 — Python에서 스레드와 프로세스, 동시성과 병렬성

**본문 13, 16, 18, 19절 · Python · 1시수**

`python_concurrency.py`는 본문 19절 예제(PID·TID 출력)와, "작업자를 늘리면 빨라지는가"를 스레드와 프로세스로 비교하는 실험을 담고 있다.

| 명령 | 하는 일 |
| --- | --- |
| `identity --workers 3` | 메인 + 작업 스레드 3개의 PID와 `threading.get_native_id()` |
| `compare --work cpu` | 정수 제곱 합 800만 번을 작업자 1·2·4개로 나눠 스레드로, 프로세스로 실행 |
| `compare --work wait` | 0.1초 잠자기 8개를 같은 방식으로 실행 (**실제 I/O가 아닌 기다림 모형**) |

출력 첫 줄에 Python 버전과 **GIL 상태**가 나온다. GIL이 활성화된 CPython에서는 한 프로세스 안의 Python 스레드가 Python 바이트코드를 동시에 실행하지 못한다. 결과는 Python 빌드와 OS에 따라 달라진다.

시간은 작업자 생성부터 결과 수집까지다. 프로세스는 **만드는 비용**(인터프리터 시작, 함수·결과 전달)이 포함된다.

## 1단계: 예측

| 실험 | 스레드 4개는 1개 대비 몇 배? | 프로세스 4개는? |
| --- | --- | --- |
| `cpu` | | |
| `wait` | | |

## 2단계: 실행

```bash
python3 python_concurrency.py identity
python3 python_concurrency.py compare --work cpu
python3 python_concurrency.py compare --work wait
python3 python_concurrency.py compare --work cpu --workers 1,2,4,8
```

`identity`를 실행하는 동안의 모습은 `ps -L`로 보기엔 너무 짧다. 대신 출력의 PID 종류(1개)와 TID 종류(4개)를 Lab 3 `thread_anatomy`와 비교한다.

## 3단계: 해석

| 관찰 | 본문 개념 |
| --- | --- |
| `wait`는 스레드를 늘리면 거의 비례해 빨라진다 | 동시성: 기다리는 동안 다른 스레드가 진행된다 (13절) |
| `cpu`는 스레드를 늘려도 그대로다 | GIL: 한 번에 한 스레드만 Python 코드를 실행 (18절) |
| `cpu`는 프로세스를 늘리면 빨라지지만 작업자 수만큼은 아니다 | 병렬성 + 생성·전달 비용 (13, 18절) |
| 프로세스 1개가 스레드 1개보다 느리다 | 프로세스 생성 비용 |

## 해석 질문

1. 카메라 입력(기다림)과 전처리(계산)가 섞인 Python 파이프라인에서, 어느 부분을 스레드로, 어느 부분을 프로세스로 나누겠는가? 근거는?
2. NumPy·OpenCV·추론 런타임의 C 코드는 실행 중 GIL을 놓는 경우가 많다. 그렇다면 "Python 스레드는 CPU 작업에 소용없다"는 말은 언제 틀리는가? (확인하려면 무엇을 측정해야 하는가?)
3. 작업자 수를 논리 CPU 수보다 크게 하면 `cpu` 실험은 어떻게 될까? 측정으로 확인한다.

## Windows PC에서

`python3` 대신 `python`. Windows의 `ProcessPoolExecutor`는 `fork`가 아니라 새 인터프리터를 시작(`spawn`)하므로 Linux보다 생성 비용이 크다.

이 PC(Ryzen 7 9800X3D, 논리 CPU 16개, Python 3.12, GIL 활성)에서 본 값:

| 실험 | 스레드 1 → 2 → 4 (ms) | 프로세스 1 → 2 → 4 (ms) |
| --- | --- | --- |
| `cpu` | 233 → 227 → 226 (1.03배) | 351 → 234 → 167 (2.10배) |
| `wait` | 802 → 402 → 201 (3.99배) | 908 → 510 → 319 (2.84배) |

## 검증

```bash
python3 -m unittest discover -s . -v
```

- `identity`: PID 1종, TID가 스레드 수만큼 서로 다름 (Barrier로 모든 스레드가 동시에 살아 있을 때 기록하므로 TID 재사용이 섞이지 않는다)
- 구간 나누기가 빈틈·겹침 없이 전체를 덮고, 부분 합 = 전체 합
- 스레드와 프로세스의 계산 결과가 같음
- `wait`를 스레드 8개로 하면 직렬 시간의 절반보다 짧음
- 작업자 수 입력 검증 (1 포함, 1~16)

시간 비율은 장비마다 달라 테스트로 판정하지 않는다. 판정은 worksheet에 측정 조건과 함께 기록한다.
