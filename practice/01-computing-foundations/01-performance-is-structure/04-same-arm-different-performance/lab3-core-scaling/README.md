# Lab 3 · 코어가 1.5배 많으면 1.5배 빠를까?

**핵심 질문: 4코어 장비와 6코어 장비의 차이는 어떤 작업에서 드러나고, 어떤 작업에서 사라지는가?**

본문 03절 "코어가 많으면 얼마나 빨라질까?", 09절 ① 메모리 대역폭, 14절 오해 표를 측정으로 확인한다.

[`core_scaling.c`](core_scaling.c)는 같은 양의 일을 스레드 1개부터 `max_threads`개까지 나눠 처리한다.

| 인자 | 의미 |
| --- | --- |
| `compute` | 원소마다 정수 해시를 계산해 더한다. 메모리를 거의 쓰지 않는 **계산 중심** 작업 |
| `memory` | 256 MiB 배열을 두 번 읽어 더한다. 캐시에 들어가지 않는 **메모리 대역폭 중심** 작업 |
| `serial_percent` | 전체 일 중 이 비율은 main 스레드 혼자 먼저 처리한다. **병렬화할 수 없는 부분** |

출력의 `amdahl`은 암달의 법칙 예측값 `1 / (s + (1 − s) / N)`이다(s = 직렬 비율, N = 스레드 수). `checksum`이 모든 줄에서 `일치`여야 측정이 올바르다. 일을 어떻게 나눠도 합계는 같아야 하기 때문이다.

## 1단계 · 예측 (worksheet 3번)

내 장비의 코어 수(Lab 1)를 보고 다음 표의 speedup을 예측한다.

| 실행 | 스레드 = 코어 수일 때 예상 speedup |
| --- | --- |
| `compute`, 직렬 0% | |
| `compute`, 직렬 20% | |
| `memory`, 직렬 0% | |

## 2단계 · 측정

```bash
make
./core_scaling compute 4 0        # Jetson Orin Nano는 6
./core_scaling compute 4 20
./core_scaling compute 4 50
./core_scaling memory 4 0
```

## 3단계 · 해석

1. `compute 0%`: speedup이 스레드 수를 따라가는가? 코어 수보다 많은 스레드를 주면 어떻게 되는가?
2. `compute 20%`, `50%`: 측정값이 `amdahl` 열과 비슷한가? 코어를 무한히 늘려도 넘을 수 없는 한계는 몇 배인가?
   ```bash
   python3 ../lab4-bottleneck-and-sustained/pipeline_model.py amdahl --serial-fraction 0.2 --workers 1 2 4 6 100
   ```
3. `memory 0%`: 직렬 부분이 없는데도 speedup이 일찍 멈춘다면 무엇이 병목인가? 모든 코어가 **같은 메모리 컨트롤러와 RAM**을 나눠 쓴다(본문 04절 SoC 그림). 3차시 Lab 2의 `read_GB/s`와 비교한다.
4. 반 전체 결과로 Raspberry Pi 4(4코어)와 Jetson Orin Nano(6코어)를 비교한다. 한 스레드 성능(1줄)의 차이와 코어 수에 따른 차이를 **따로** 설명한다. 둘 중 무엇이 마이크로아키텍처의 차이이고, 무엇이 코어 수의 차이인가?

## 결론으로 적을 것

"6코어니까 4코어보다 1.5배 빠르다"가 **맞는 작업**과 **틀리는 작업**을 이번 측정에서 하나씩 찾아 근거와 함께 적는다.

## Windows PC에서

`make`와 실행 모두 동작한다. 논리 CPU 수가 물리 코어 수의 2배인 PC(SMT)에서는 물리 코어 수를 넘는 지점부터 효율이 떨어진다. 코어 하나를 두 스레드가 나눠 쓰기 때문이다. 코어 수는 `Get-CimInstance Win32_Processor | Select-Object NumberOfCores, NumberOfLogicalProcessors`로 확인한다.

## 측정의 한계

- 측정 시간에는 스레드 생성·join 시간이 포함된다. 작업 시간에 비하면 작지만, 스레드가 많을수록 커진다.
- 스레드가 어느 코어에서 실행될지는 운영체제가 정한다. 다른 무거운 프로그램을 끄고 측정한다.
- 장비 온도가 오르면 클록이 낮아질 수 있다(Lab 4-B). 측정 사이에 잠시 쉬고, 같은 조건으로 3번 반복해 비슷한지 확인한다.
