# Lab 2 · 같은 소스, 다른 기계어, 다른 결과

**핵심 질문: 같은 ARMv8 계열인데, 왜 한 장비용으로 빌드한 프로그램이 다른 장비에서 느리거나 아예 실행되지 않을 수 있는가?**

[`isa_kernels.c`](isa_kernels.c)의 두 함수는 어떤 ARMv8 코어에서도 의미가 같다.

| 함수 | 하는 일 | 쓸 수 있는 명령이 ISA 버전에 따라 다르다 |
| --- | --- | --- |
| `dot_product_int8` | int8 배열 두 개의 내적 (양자화 AI 추론의 기본 연산) | ARMv8.2 dot product 확장이 있으면 `sdot` |
| `increment_counter_repeatedly` | 원자적 덧셈 반복 (3차시 Lab 4의 카운터) | ARMv8.1 LSE가 있으면 `ldadd` 한 명령, 없으면 `ldxr`/`stxr` 재시도 루프 |

## 1단계 · 어느 PC에서나: 코어별 기계어 비교

Clang은 다른 ISA용 어셈블리도 만들 수 있다. `isa_kernels.c`는 운영체제 라이브러리를 쓰지 않아 대상 장비 없이도 된다.

```bash
make assembly-cross          # kernels_cortex-a72.s, kernels_cortex-a78ae.s
grep -nE '\s(sdot|ldadd|ldxr|stxr|smull2?|saddw2?)\s' kernels_cortex-a72.s kernels_cortex-a78ae.s
```

Windows PowerShell에서는 `Select-String -Path kernels_cortex-*.s -Pattern '\s(sdot|ldadd|ldxr|stxr|smull2?|saddw2?)\s'`.

- Cortex-A72용과 Cortex-A78AE용에서 내적 반복문의 핵심 명령은 각각 무엇인가?
- 원자적 덧셈은 각각 몇 개의 명령으로 이루어지는가? `ldxr`/`stxr` 루프는 왜 "재시도"가 필요한가?
- Lab 1 `compare` 결과의 `atomics`, `asimddp`와 연결한다. **ISA 확장 = 컴파일러가 쓸 수 있는 명령의 목록**이다.

## 2단계 · 장비에서: 두 수준으로 빌드해 실행

```bash
make                       # isa_features_baseline, isa_features_extended
./isa_features_baseline
./isa_features_extended ; echo "exit code: $?"
```

| 실행 파일 | AArch64에서 | x86-64 PC에서 |
| --- | --- | --- |
| `isa_features_baseline` | 컴파일러 기본 수준 (보통 ARMv8.0) | 기본 x86-64 (SSE2) |
| `isa_features_extended` | `-march=armv8.2-a+dotprod` | `-march=native` (이 PC의 모든 확장) |

두 파일은 `-march`만 다르다. 출력 첫 줄 "빌드 대상"이 각 파일에 켜진 기능이다.

### 예측 (실행 전, worksheet 2번)

- Lab 1에서 확인한 내 장비의 `Features`에 `atomics`, `asimddp`가 있는가?
- 없다면 `isa_features_extended`는 어떻게 될까? 있다면 baseline보다 빠를까?

### 관찰

- 장비가 지원하지 않는 명령을 만나면 운영체제가 프로그램을 멈춘다. 이때 `Illegal instruction` 메시지와 종료 코드 132(= 128 + SIGILL 4)를 볼 수 있다. **어느 단계 출력 직후에 멈췄는가?** 그 단계가 쓴 명령이 원인이다.
- 실행된다면 내적의 "곱셈 1회당 ns"를 비교한다. 같은 장비, 같은 소스인데 몇 배 차이인가?
- 원자적 증가 시간은 차이가 있는가? GCC는 기본 빌드에서도 원자적 연산을 `__aarch64_ldadd8_relax` 같은 함수 호출로 만들어 **실행할 때** LSE 지원 여부를 확인할 수 있다(outline atomics). `make assembly`로 만든 `kernels_baseline.s`에서 확인해 본다.

## 3단계 · 정리: "ARM이면 다 실행된다"는 왜 틀렸는가 (본문 07, 14절)

worksheet에 다음을 근거와 함께 적는다.

1. 같은 소스가 장비마다 다른 기계어가 되는 이유
2. Jetson에서 `-march=armv8.2-a+dotprod`로 빌드한 실행 파일을 Raspberry Pi 4로 복사하면 생길 수 있는 일
3. 여러 장비에 배포할 프로그램을 빌드할 때 `-march`를 어떻게 정해야 하는가? 성능과 호환성 사이의 선택이다
4. x86-64 PC에서 `-march=native`로 빌드한 파일을 오래된 PC에 배포하면? 같은 원리인가?

## Windows PC에서

`make`, `make assembly-cross`, 두 실행 파일 모두 동작한다(MSYS2 GCC/Clang). x86-64에서는 `extended`가 이 PC의 확장(AVX2 등)을 쓰므로 **같은 원리를 x86에서** 관찰할 수 있다. 내 PC 결과는 호스트 비교용으로 따로 적는다.

## 측정의 한계

- 내적은 4096개 배열을 반복하므로 L1 캐시 안에서의 계산 속도다. 메모리 대역폭 영향은 Lab 3에서 본다.
- 컴파일러 버전에 따라 생성되는 명령이 다를 수 있다. `gcc --version`, `clang --version`을 함께 기록한다.
