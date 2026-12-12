# Lab 4 · 같은 클록, 다른 CPI

**핵심 질문: GHz가 같고 명령 수도 같으면 실행 시간도 같은가?**

본문 09절의 공식을 직접 확인한다.

```text
CPU 실행 시간 ≈ 명령어 수 × 평균 CPI ÷ 클록 주파수
```

[`dependency_chain.c`](dependency_chain.c)는 같은 프로그램 안에서, 같은 클록으로, 거의 같은 수의 명령을 실행하는 두 워크로드를 비교한다.

| 워크로드 | 계산 | 특징 |
| --- | --- | --- |
| `dependent` | 한 사슬에서 `x = x * M + C`를 N번 (반복 1회에 4번) | 매 연산이 **직전 결과를 기다려야** 시작할 수 있다 |
| `independent` | 서로 무관한 사슬 4개를 N/4번씩 (반복 1회에 사슬마다 1번) | 한 사슬의 결과를 기다리는 동안 **다른 사슬을 계산할 수 있다** |

두 반복문은 1회에 곱셈 4개, 덧셈 4개, 반복 관리 명령(카운터·비교·분기)을 똑같이 실행한다. 명령어 수와 클록이 같으므로 시간 차이는 **CPI**(명령어 하나당 평균 사이클)에서 나온다.

### 코드의 `KEEP_IN_REGISTER`는 왜 있는가

처음 작성한 코드에는 이 장벽이 없었다. 그런데 GCC 16.2 `-O2`로 만든 어셈블리를 보니 `dependent` 반복문에 곱셈이 **4개가 아니라 1개**뿐이었다. 컴파일러가 `x*M+C`를 연속 4번 하는 계산을 수학적으로 같은 `x*M⁴+C'` 한 번으로 합친 것이다. 결과는 같지만 **측정하려던 연산의 3/4이 사라졌다.**

`KEEP_IN_REGISTER`는 명령어를 만들지 않으면서 컴파일러가 연산을 합치지 못하게 막는 GCC/Clang 확장 문법이다. 두 워크로드에 똑같이 적용했다.

> 교훈: 벤치마크 코드는 **컴파일러가 실제로 무엇을 만들었는지 확인하기 전까지 믿으면 안 된다.** Lab 1에서 본 최적화가 측정 실험을 조용히 무효로 만들 수 있다.

## 작업 분류

이 Lab은 성능 측정이므로 Experiment 프로파일로 기록한다. worksheet 5번 표에 **장비, OS, 컴파일러 버전, 빌드 옵션, 입력, warm-up, 반복 횟수, 측정 범위, 결과**를 모두 적는다. 기준값(통과 기준)은 없다. 측정값과 조건을 정확히 기록하는 것이 목표다.

## 1단계 · 예측

실행 전에 worksheet에 적는다.

- `dependent`와 `independent` 중 어느 쪽이 빠를까?
- 몇 배 차이가 날까? 그렇게 생각한 근거는?

## 2단계 · 빌드

```bash
make
make assembly         # dependency_chain.s 생성
```

빌드 경고가 있으면 측정하지 말고 먼저 해결한다.

`dependency_chain.s`에서 `run_dependent_chain`과 `run_independent_chains` 반복문을 찾아 본다.

- 두 반복문에 곱셈(AArch64 `madd` 또는 `mul`, x86-64 `imul`)이 **각각 4개씩** 있는지 확인한다.
- `dependent`는 4개 곱셈이 모두 **같은 레지스터**를, `independent`는 **서로 다른 레지스터 4개**를 쓰는지 확인한다. 이것이 의존성의 차이가 기계어에 나타난 모습이다.
- AArch64에서는 곱셈과 덧셈이 `madd` 명령 하나로 합쳐져 있을 수 있다.
- Clang은 두 함수를 `main` 안으로 펼쳐 넣기도 한다(inlining). 함수 이름으로 찾을 수 없으면 `main` 안에서 곱셈 4개가 연속된 반복문을 찾는다.
- 측정 전에 **실제로 비교하려던 명령이 생성되었는지 확인하는 습관**이 Lab 1과 이 Lab을 잇는 고리다.

## 3단계 · 측정

```bash
./dependency_chain                    # 기본: 2억 연산, 7회 반복, 두 워크로드 모두
./dependency_chain 200000000 7 both   # 위와 같음 (인자를 명시)
```

출력 형식:

```text
operation_count=200000000 repetition_count=7 (warm-up 1회 제외)
workload          min ns/op     median ns/op   checksum
dependent               ...              ...   0x...
independent             ...              ...   0x...
median 비율 (dependent / independent): ...
```

- `ns/op`: 연산(곱셈+덧셈) 한 번에 걸린 평균 시간(나노초).
- `min`과 `median`을 모두 기록한다. 둘의 차이가 크면 측정 중 다른 작업이 끼어든 것이다.
- `checksum`은 계산 결과를 실제로 사용했다는 증거다. 결과를 쓰지 않으면 컴파일러가 반복문 자체를 지울 수 있다.

측정 시 주의:

- 다른 무거운 프로그램(브라우저, 학습 작업)을 끄고 측정한다.
- 같은 명령을 3번 실행해 결과가 비슷한지 확인한다.
- Raspberry Pi는 과열되면 클록을 낮춘다(thermal throttling). 측정 중 Lab 3의 `scaling_cur_freq`를 다른 터미널에서 확인한다.

## 4단계 · 사이클로 환산 (선택: perf가 있을 때)

`perf`가 설치되어 있고 성능 계수기 접근이 허용되어 있다면 사이클과 명령 수를 직접 센다.

```bash
perf stat -e cycles,instructions ./dependency_chain 200000000 3 dependent
perf stat -e cycles,instructions ./dependency_chain 200000000 3 independent
```

| 출력 항목 | 의미 |
| --- | --- |
| `cycles` | 실행에 쓴 클록 사이클 수 |
| `instructions` | 실행한 명령어 수 |
| `insn per cycle` (IPC) | instructions ÷ cycles. **CPI = 1 ÷ IPC** |

두 워크로드의 `instructions`는 거의 같은데 `cycles`는 다른지 확인한다. 이것이 본문 09절의 CPI 차이를 직접 보여 주는 증거다.

`perf`가 없거나 권한 오류가 나면 worksheet에 **NOT RUN(사유)** 으로 기록하고, 대신 Lab 3에서 확인한 현재 클록으로 대략 환산한다.

```text
연산당 사이클 ≈ (ns/op) × (현재 클록 GHz)
```

클록이 측정 중에 변할 수 있으므로 이 값은 **추정치**로 표시한다.

## 5단계 · 해석

1. 비율이 1보다 크다면, 같은 클록에서 왜 `independent`가 더 빠른가? Lab 2-B의 파이프라인 그림을 이용해 설명한다.
2. `dependent`의 연산당 사이클 수는 무엇을 의미하는가? (힌트: 곱셈 한 번이 끝나야 다음 곱셈을 시작할 수 있다면 그 사이클 수는 곱셈의 무엇인가?)
3. 사슬을 8개로 늘리면 계속 빨라질까? 어디서 멈출까? 그 한계를 정하는 것은 ISA인가, 마이크로아키텍처인가?
4. 반 전체 결과를 모아 Raspberry Pi와 Jetson의 비율을 비교한다. **둘 다 AArch64인데** 비율이 같은가? → 4차시 "같은 ARM, 다른 성능"

## 확장 과제 (선택)

- `CFLAGS`에서 `-O2`를 `-O0`으로 바꿔 다시 측정한다. 두 워크로드의 차이는 커지는가, 작아지는가? `make assembly`로 이유를 찾는다.
- `-fno-tree-vectorize`를 빼고 빌드한 뒤 어셈블리와 측정값을 비교한다. 컴파일러가 SIMD 명령을 썼는가?
- `dependency_chain.c`에서 `run_dependent_chain`의 `KEEP_IN_REGISTER` 네 줄을 지우고 다시 측정한다. `dependent`가 갑자기 빨라졌다면 CPU가 빨라진 것인가, 컴파일러가 일을 줄인 것인가? 어셈블리로 증명한다. (실험 후 원래대로 되돌린다)
- 빌드 옵션을 바꾼 뒤에는 `make clean`을 먼저 실행한다.
