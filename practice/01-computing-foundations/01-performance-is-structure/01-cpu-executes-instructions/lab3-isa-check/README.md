# Lab 3 · 내 장비의 ISA와 마이크로아키텍처 확인하기

**핵심 질문: "ARM이다"라는 말은 무엇을 알려 주고, 무엇을 알려 주지 않는가?**

본문 07~08절: ISA는 "어떤 명령을 실행할 수 있는가", 마이크로아키텍처는 "그 명령을 내부에서 어떻게 처리하는가"다.
이 Lab에서는 장비가 스스로 보고하는 정보로 두 가지를 구분한다. 코드는 작성하지 않는다. 모든 명령은 **읽기 전용**이다.

## 1단계 · ISA 확인

```bash
uname -m
```

| 출력 | 의미 |
| --- | --- |
| `aarch64` | ARM 64비트 ISA (AArch64) |
| `armv7l` | ARM 32비트 ISA (32비트 OS가 설치된 경우) |
| `x86_64` | x86-64 ISA |

> 같은 Raspberry Pi 4라도 32비트 OS를 설치하면 `armv7l`이 나온다. `uname -m`은 **현재 실행 중인 커널의 아키텍처**이며, 하드웨어가 지원하는 최대 범위와 다를 수 있다.

## 2단계 · CPU 코어(마이크로아키텍처) 확인

```bash
lscpu
```

다음 항목을 worksheet 4번 표에 옮겨 적는다. 항목이 없으면 "표시 안 됨"으로 적는다(지어내지 않는다).

| lscpu 항목 | 무엇을 알려 주는가 |
| --- | --- |
| `Architecture` | ISA |
| `Model name` | 코어 설계 이름 (예: Cortex-A72, Cortex-A76, Cortex-A78AE) |
| `CPU(s)` | 논리 CPU 수 |
| `CPU max MHz` / `CPU min MHz` | 클록 범위 (고정값이 아니다) |
| `L1d`, `L1i`, `L2`, `L3` cache | 캐시 구성 — 마이크로아키텍처·SoC 설계의 일부 |
| `Flags` | 지원하는 ISA 확장 (예: `asimd`=NEON SIMD, `crc32`, `atomics`) |

`lscpu`가 코어 이름을 보여 주지 않으면 다음으로 보완한다.

```bash
grep -m 4 -E "CPU implementer|CPU part|CPU architecture|CPU variant" /proc/cpuinfo
```

`CPU implementer 0x41`은 Arm Ltd. 설계를, `CPU part`는 코어 종류를 나타낸다. part 번호와 코어 이름의 대응은 Arm 공식 문서(각 코어 Technical Reference Manual의 MIDR_EL1 항목)에서 확인한다.

## 3단계 · 현재 클록 확인

```bash
cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq   # kHz 단위
cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor
```

명령을 몇 번 반복해서 실행한다. 값이 바뀌는가? 부하가 없을 때와 Lab 4 실행 중일 때를 비교한다.
**사양표의 GHz는 최대값일 뿐, 지금 이 순간의 클록이 아니다.**

## 4단계 · 실행 파일은 ISA에 묶여 있다

```bash
file /bin/ls
file ../lab4-cpi-clock/dependency_chain   # Lab 4 빌드 후
```

출력의 `ARM aarch64` 또는 `x86-64` 부분이 그 실행 파일이 담고 있는 기계어의 ISA다.

다른 ISA의 실행 파일을 실행하면 어떻게 되는지는 강사가 준비한 예시로 확인한다(예: x86-64용으로 빌드한 파일을 Raspberry Pi에서 실행). 커널은 보통 `Exec format error`와 비슷한 메시지로 실행을 거부한다. 단, 시스템에 에뮬레이터(binfmt + QEMU 등)가 등록되어 있으면 느리게 실행될 수 있으므로 결과를 그대로 기록한다.

## 5단계 · 반 전체 비교

반 전체 결과를 모아 표를 완성한다.

| 장비 | `uname -m` | Model name | 최대 클록 | L2 / L3 |
| --- | --- | --- | --- | --- |
| Raspberry Pi 4 | | | | |
| Raspberry Pi 5 | | | | |
| Jetson Orin | | | | |
| x86-64 PC | | | | |

## 생각해 볼 것

1. 위 표에서 ISA가 같은 장비끼리 묶어 본다. 같은 ISA인데 무엇이 다른가?
2. Lab 1에서 만든 AArch64용 `add_numbers.o`를 다른 ARM 보드로 옮기면 실행 가능한가? x86-64 PC로 옮기면?
3. "같은 실행 파일이 돌아간다"와 "같은 속도로 돌아간다"는 왜 다른 주장인가? → Lab 4와 4차시 "같은 ARM, 다른 성능"
