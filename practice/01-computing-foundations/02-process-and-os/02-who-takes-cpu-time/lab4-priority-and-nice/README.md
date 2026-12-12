# Lab 4 — 우선순위를 낮추면 무슨 일이 생기는가

**본문 13~15, 17절 · Python + 명령줄 · 1시수**

`priority_share.py`는 계산만 하는 자식 프로세스 여러 개를 **CPU 하나에 고정**하고, 일부의 우선순위만 낮춘 채 **같은 구간** 동안 돌려 각자 해낸 일의 몫을 비교한다. 부모가 시작 신호와 멈춤 신호를 모두 보내므로, CPU를 받지 못한 프로세스는 그만큼 일을 못 한 것으로 드러난다.

| OS | 우선순위를 낮추는 방법 | 기대 동작 |
| --- | --- | --- |
| Linux | `os.nice(n)` (n = 0~19) | 일반 작업에서 nice는 **상대적인 CPU 몫의 가중치**다(본문 14절). 예측 몫 = 가중치 / 가중치 합 |
| Windows | nice > 0이면 우선순위 클래스를 `BELOW_NORMAL`로 | Windows는 nice가 없고 우선순위 방식이 다르다 |

**안전 범위:** 우선순위는 **낮추기만** 한다. 음수 nice(높이기)와 실시간 정책(`SCHED_FIFO`, `SCHED_RR`, `SCHED_DEADLINE`)은 쓰지 않는다. 본문 15절: 실시간 정책을 잘못 적용하면 일반 작업이 실행 기회를 잃을 수 있다. 관리자 권한(`sudo`)도 쓰지 않는다. 바뀌는 것은 이 프로그램이 만든 자식 프로세스뿐이다.

## 1단계: 예측

```bash
python3 priority_share.py predict --nice 0,5,10
python3 priority_share.py predict --nice 0,1
```

Linux 커널의 nice → 가중치 표(nice 0 = 1024, nice 5 = 335, nice 10 = 110, …)로 예측한 몫이 나온다. nice가 1 오를 때마다 가중치는 약 1.25배 작아진다.

| 실험 | 예측: worker-1 몫 | 예측: worker-2 몫 |
| --- | --- | --- |
| `share --nice 0,0` | | |
| `share --nice 0,5` | | |
| `share --nice 0,10` | | |
| `share --nice 0,5 --free` | | |

## 2단계: 실제로 나눠 쓰기

```bash
python3 priority_share.py share --nice 0,0 --seconds 3
python3 priority_share.py share --nice 0,5 --seconds 3
python3 priority_share.py share --nice 0,10 --seconds 3
python3 priority_share.py share --nice 0,5 --seconds 3 --free
```

실행 중에 다른 터미널에서 본다(본문 16절).

```bash
ps -eo pid,stat,pri,ni,pcpu,comm --sort=-pcpu | head
```

`NI` 열에 0과 5가 보이고 `%CPU`가 예측 몫 근처인지 확인한다. `--free`(고정하지 않음)에서는 코어가 충분하므로 nice와 상관없이 둘 다 100% 가까이 받는다. **우선순위는 CPU를 두고 경쟁할 때만 의미가 있다.**

## 3단계: Edge AI 상황으로 옮기기 (본문 17절)

모듈 1 · 5차시 Lab 2의 `periodic_jitter`(주기 작업의 늦음 측정, `../../../01-performance-is-structure/05-measure-not-spec/lab2-periodic-jitter/`)를 이 Lab의 계산 프로세스와 함께 돌려 본다.

```bash
python3 priority_share.py share --nice 10,10,10,10 --seconds 30 --free &   # 배경 계산 (nice 10)
../../../01-performance-is-structure/05-measure-not-spec/lab2-periodic-jitter/periodic_jitter 1000 20 200
```

배경 계산을 nice 0으로 돌렸을 때와 비교한다. 배경 계산을 `nice 10`으로 낮추면 주기 작업의 늦음(lateness) p99가 줄어드는가? 결과를 worksheet 4번에 적는다. 줄지 않았다면, 우선순위 말고 무엇이 지연을 만들고 있는지(코어 수, 전원 상태, 다른 프로세스) 추측한다.

## 해석 질문

1. Linux의 nice 5와 Windows의 `BELOW_NORMAL`은 같은 "우선순위 낮추기"인데 결과가 어떻게 달랐는가? 기아(Starvation)와 어떤 관계인가?
2. 낮은 우선순위 작업이 잠금(mutex)을 쥔 채로 높은 우선순위 작업이 그 잠금을 기다리면 어떤 일이 생기는가? (본문 14절 우선순위 역전)
3. 추론 스레드의 우선순위를 높이는 대신 할 수 있는 설계는? (작업 분리, 코어 배치, 프레임 버리기 정책 등)

## Windows PC에서

`python3` 대신 `python`. `ps ... ni` 대신 작업 관리자 → 세부 정보 → 우선 순위 열.

이 PC(Windows 11, Python 3.12)에서 본 값 (CPU 0에 고정, 3초):

| 실행 | worker-1 (NORMAL) | worker-2 (BELOW_NORMAL) | Linux 예측 |
| --- | --- | --- | --- |
| `--nice 0,0` | 50.5% | 49.5% (NORMAL) | 50% / 50% |
| `--nice 0,5` | 98.9% | 1.1% | 75.3% / 24.7% |
| `--nice 0,5,5` | 99.5% | 0.5%, 0.0% | 60.4% / 19.8% / 19.8% |
| `--nice 0,5` (10초) | 99.0% | 1.0% | 75.3% / 24.7% |
| `--nice 0,5 --free` | 49.7% | 50.3% | (경쟁 없음) |

Windows에서는 우선순위 클래스가 다르면 높은 쪽이 거의 독점하고, 낮은 쪽은 기아 방지 장치 덕분에 가끔(약 1%) 실행될 뿐이다. 처음 만든 버전은 각 자식이 자기 시작 시각부터 3초를 쟀는데, 그러면 `BELOW_NORMAL` 자식이 **NORMAL 자식이 끝난 뒤에야** 시작해 둘 다 100%처럼 보였다. 그래서 부모가 모든 자식의 시작과 멈춤을 함께 정하도록 고쳤다. **측정 구간을 맞추지 않으면 기아도 보이지 않는다.**

Linux의 가중치 방식 결과는 이 PC에서 확인하지 못했다. Raspberry Pi·Jetson에서 측정한다.

## 검증

```bash
python3 -m unittest discover -s . -v
```

- 예측: 같은 nice면 50/50, nice 0·5 = 1024/(1024+335), nice 단계마다 약 1.25배, 범위 밖 nice 거부
- 멈춤 신호가 오면 계산을 멈춘다 (가짜 신호)
- 실제 실행: nice 0 둘을 CPU 하나에 고정하면 둘 다 의미 있는 몫(25% 초과)을 받는다
- 음수 nice(우선순위 높이기)와 9개 이상의 프로세스 요청을 실행 전에 거부
