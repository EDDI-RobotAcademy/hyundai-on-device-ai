# Worksheet · 같은 ARM, 다른 성능

이 파일을 복사해 `worksheet-<이름>.md`로 작성한다.
**예측 칸은 실행 전에 채운다.** 예측이 틀린 것은 감점 대상이 아니라 학습 기록이다.
실행하지 못한 항목은 비워 두지 말고 `NOT RUN (사유)`로 적는다. Windows PC 결과는 "호스트"로 표시해 장비 결과와 구분한다.

## 0. 실습 환경

| 항목 | 값 |
| --- | --- |
| 장비 (예: Raspberry Pi 4 4GB, Jetson Orin Nano 8GB, Windows PC) | |
| OS / 커널 (`uname -a`) | |
| 컴파일러 (`gcc --version`, `clang --version` 첫 줄) | |
| 전력 모드 (Jetson `nvpmodel -q`) / 냉각 (방열판·팬) | |

---

## 1. Lab 1 · 신원 카드

### 예측과 결과

| 단계 | 예측: Raspberry Pi 4 | 예측: Jetson Orin Nano | 내 장비 결과 (`arm_identity.py`) |
| --- | --- | --- | --- |
| ① ISA (`uname -m`, CPU architecture) | | | |
| ② CPU 코어 (이름 × 개수) | | | |
| ③ SoC (compatible 뒤쪽) | | | |
| ④ 보드 (model) | | | |
| RAM (`free -h`) | | | |
| `getconf LONG_BIT` / `dpkg --print-architecture` | | | |

### 두 장비의 기능 비교 (`compare`)

| 기능 | 처음 등장한 버전 | Raspberry Pi 4 | Jetson Orin Nano | 의미 |
| --- | --- | --- | --- | --- |
| `atomics` | | | | |
| `asimddp` | | | | |
| `fphp` / `asimdhp` | | | | |
| `aes` / `sha2` | | | | |
| 그 밖에 한쪽에만 있는 것 | | | | |

- 두 코어가 각각 ARMv8의 몇 번째 버전까지 구현했다고 추정하는가? 근거:

---

## 2. Lab 2 · 같은 소스, 다른 기계어

### 코어별 기계어 (`make assembly-cross`)

| 함수 | Cortex-A72의 핵심 명령 | Cortex-A78AE의 핵심 명령 |
| --- | --- | --- |
| `dot_product_int8` | | |
| `increment_counter_repeatedly` | | |

### 두 수준 빌드 실행

| 실행 파일 | 예측 (실행됨/멈춤, 더 빠름/같음) | 빌드 대상 출력 | 내적 ns/곱셈 | 원자 증가 ns/회 | 종료 코드 |
| --- | --- | --- | --- | --- | --- |
| `isa_features_baseline` | | | | | |
| `isa_features_extended` | | | | | |

- `extended`가 멈췄다면 어느 단계 직후였고, 원인 명령은 무엇으로 추정하는가:
- 여러 장비에 배포할 프로그램의 `-march`를 정하는 기준:

---

## 3. Lab 3 · 코어 수와 속도 향상

| 실행 | 예측 speedup (스레드 = 코어 수) | 측정 speedup | amdahl 열 | 1 스레드 elapsed_ms |
| --- | --- | --- | --- | --- |
| `compute`, 직렬 0% | | | | |
| `compute`, 직렬 20% | | | | |
| `compute`, 직렬 50% | | | | |
| `memory`, 직렬 0% | | | | |

- `memory`에서 speedup이 멈춘 스레드 수와 그 이유:
- "6코어니까 1.5배 빠르다"가 맞는 작업 / 틀리는 작업:

### 반 전체 비교

| 장비 | 코어 수 | compute 1 스레드 ms | compute 최대 speedup | memory 최대 speedup |
| --- | --- | --- | --- | --- |
| Raspberry Pi 4 | | | | |
| Jetson Orin Nano | | | | |
| 호스트 PC | | | | |

- 한 스레드 성능 차이(마이크로아키텍처·클록)와 코어 수 차이를 나눠 설명:

---

## 4. Lab 4 · 병목과 유지 성능

### 4-A 파이프라인 (가상 값)

| 실험 | 지연 ms (전 → 후) | 파이프라인 FPS (전 → 후) | 병목 (전 → 후) |
| --- | --- | --- | --- |
| `lecture` (추론 2배) | | | |
| 전송 3배 | | | |
| 카메라 60 FPS + 추론 4배 | | | |

- Latency와 Throughput 중 하나만 좋아진 경우와 이유:

### 4-B 유지 성능

| 항목 | 값 |
| --- | --- |
| 측정 전 온도 / `get_throttled` 또는 전력 모드 | |
| 사용한 thermal_zone 번호와 type | |
| 처음 5초 평균 M_hashes/s | |
| 마지막 5초 평균 M_hashes/s, 유지율 | |
| 최고 온도, 그때의 클록 | |
| 측정 후 `get_throttled` | |

- 처음 10초만 측정해 발표하면 생기는 문제:

---

## 5. 장치 선택 (본문 13절)

각 상황에서 장치를 고르고, **어떤 측정으로 그 선택을 검증할지**까지 적는다. 정답은 하나가 아니다.

| 상황 | 선택 | 근거 (오늘 측정과 연결) | 검증할 측정 |
| --- | --- | --- | --- |
| A. 온도·진동 센서를 1초마다 읽어 서버로 전송 | | | |
| B. 카메라 2대로 사람을 실시간 탐지, 경보 지연 200 ms 이내 | | | |
| C. 카메라 + 모터 제어 + 네트워크 + AI 동시 동작 | | | |

---

## 6. 개념 확인

**Q1.** (본문 15절) Raspberry Pi 4와 Jetson Orin Nano에 대한 설명으로 가장 올바른 것은?

1. 두 제품 모두 ARM 계열 CPU를 사용하므로 명령 처리 속도와 AI 성능은 동일하다.
2. Jetson Orin Nano는 GPU가 있으므로 CPU 없이도 운영체제와 모든 프로그램을 실행한다.
3. 같은 ARM 계열이라도 CPU 코어의 내부 설계, SoC 구성, 메모리, GPU 및 소프트웨어가 달라 실제 성능과 적합한 용도가 달라진다.
4. Raspberry Pi 4의 RAM을 8GB로 늘리면 Jetson Orin Nano와 동일한 AI 가속 성능을 확보한다.

답: ___ / ①을 **Lab 2 결과**로, ④를 **Lab 3 또는 본문 09절**로 반박하라:

**Q2.** (본문 12절) 다음을 "ISA·아키텍처 이름 / 처리 장치·칩 유형 / 제품 이름"으로 분류하라: ARM, x86, RISC-V, Xtensa, CPU, GPU, MCU, SoC, Raspberry Pi 4, Jetson Orin Nano, ESP32 보드. 실습에서 쓰는 ESP32 IMU 보드의 코어 종류를 말하려면 무엇을 먼저 확인해야 하는가?

**Q3.** (본문 14절) 다음 주장 중 두 개를 골라 오늘의 **측정 결과**로 반박하라.
- "같은 ARM이면 성능이 같다."
- "Armv8이면 모든 기능이 완전히 동일하다."
- "코어가 6개면 4개보다 늘 1.5배 빠르다."
- "처음 측정한 성능이 계속 유지된다."

**Q4.** Lab 4-A에서 AI 추론을 2배 빠르게 했는데 FPS가 1.2배만 올랐다. 팀원이 "추론 최적화가 잘못됐다"고 말한다. 무엇을 근거로 어떻게 답하겠는가?

<details>
<summary>Q2 분류 (풀이 후 열기)</summary>

- ISA·아키텍처 이름: ARM, x86, RISC-V, Xtensa
- 처리 장치·칩 유형: CPU, GPU, MCU, SoC
- 제품 이름: Raspberry Pi 4, Jetson Orin Nano, ESP32 보드
- ESP32 제품군은 모델에 따라 Xtensa 또는 RISC-V 코어를 쓴다. 보드에 탑재된 칩의 **정확한 모델명**(칩 표면 인쇄, 보드 제조사 문서)을 먼저 확인한다.

</details>
