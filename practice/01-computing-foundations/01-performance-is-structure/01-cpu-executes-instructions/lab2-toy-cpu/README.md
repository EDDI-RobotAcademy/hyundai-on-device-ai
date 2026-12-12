# Lab 2 · 장난감 CPU로 Fetch → Decode → Execute 추적하기

**핵심 질문: CPU는 한 명령을 어떤 단계로 처리하는가?**

[`toy_cpu.py`](toy_cpu.py)는 **TOY-32**라는 교육용 CPU를 흉내 낸다. 실제 ISA는 아니지만 본문에 나온 구성요소가 모두 들어 있다.

| 본문 용어 | 코드에서 찾을 곳 |
| --- | --- |
| 레지스터 (r0~r7) | `CpuState.registers` |
| 프로그램 카운터 (PC) | `CpuState.program_counter` |
| 메모리 | `ToyCpu._instruction_memory` (명령어), `CpuState.data_memory` (데이터) |
| Fetch | `ToyCpu.fetch()` |
| Decode | `decode_instruction()` |
| Execute (ALU, 분기, 메모리 접근) | `ToyCpu.execute()` |
| ISA (명령어 집합, 인코딩 규칙) | `Opcode`, `OPERAND_LAYOUTS`, 파일 맨 위 docstring |
| 기계어 ↔ 어셈블리 | `encode_instruction()`, `assemble()`, `DecodedInstruction.to_assembly()` |

## TOY-32 명령어 집합

| 명령 | 예시 | 동작 |
| --- | --- | --- |
| `MOVI` | `MOVI r0, 3` | r0 ← 3 |
| `ADD` | `ADD r2, r0, r1` | r2 ← r0 + r1 |
| `SUB` | `SUB r2, r0, r1` | r2 ← r0 − r1 |
| `ADDI` | `ADDI r0, r0, 1` | r0 ← r0 + 1 |
| `BNE` | `BNE r0, r1, loop` | r0 ≠ r1 이면 PC ← loop |
| `LOAD` | `LOAD r3, [16]` | r3 ← 메모리[16] |
| `STORE` | `STORE r2, [16]` | 메모리[16] ← r2 |
| `HALT` | `HALT` | 실행 종료 |

인코딩은 32비트 고정 길이다: `opcode(8) | rd(4) | rs1(4) | rs2(4) | immediate(12)`.
레지스터는 32비트이며, 범위를 넘는 계산 결과는 하위 32비트만 남는다.

## Lab 2-A · Fetch/Decode/Execute 추적 (2시수)

### 1. 손으로 먼저 디코딩한다

실행하기 전에 worksheet 2번 표에 다음 기계어를 직접 해석해 적는다.

```text
0x01000003   0x01100005   0x02201000   0xFF000000
```

힌트: 가장 왼쪽 두 자리가 opcode, 그다음 한 자리씩 rd, rs1, rs2, 마지막 세 자리가 immediate다.

### 2. 실행해서 확인한다

이 Lab 폴더에서:

```bash
python3 toy_cpu.py --program add-three-and-five --machine-code --trace
```

> Windows 콘솔에서 한글이 깨지면 `set PYTHONIOENCODING=utf-8`(cmd) 또는 `$env:PYTHONIOENCODING='utf-8'`(PowerShell)을 먼저 실행한다.

### 3. 반복문을 추적한다

```bash
python3 toy_cpu.py --program sum-one-to-ten --trace
```

출력의 `PC` 열을 따라가며 다음을 확인한다.

- PC는 대부분 1씩 증가한다. 언제 증가하지 않는가?
- `BNE`가 실행된 직후 PC는 어디로 가는가? 마지막 `BNE`는 왜 다른가?
- 명령어 메모리는 8칸인데 실행된 명령은 몇 개인가? **프로그램 크기와 실행 명령 수는 다르다.**

### 4. 직접 프로그램을 작성한다

`my_program.asm` 파일을 만들어 실행한다.

```bash
python3 toy_cpu.py --source my_program.asm --trace
```

과제: 데이터 메모리 0번지와 1번지의 값을 바꾸는(swap) 프로그램. 시작할 때 두 칸에 값을 `STORE`로 넣고, 마지막에 `HALT`한다.

## Lab 2-B · 파이프라인과 CPI (3시수)

실행 결과 마지막 두 줄은 같은 프로그램을 두 가지 CPU 구조로 실행했을 때의 **추정 사이클 수**다.

| 모델 | 규칙 |
| --- | --- |
| 순차 실행 | 명령마다 Fetch·Decode·Execute 3사이클. 총 사이클 = 명령 수 × 3 |
| 3단계 파이프라인 | 세 단계를 겹쳐 실행. 총 사이클 = 2(채우기) + 명령 수 + 성립한 분기 수 × 2 |

파이프라인 모델에서 분기 1회가 2사이클을 잃는 이유: CPU는 `BNE`가 Execute 단계에 도달해서야 분기 성립 여부를 안다. 그동안 이미 **다음 두 명령을 Fetch·Decode해 두었는데** 분기가 성립하면 그 작업을 버려야 한다.

```text
사이클        1   2   3   4   5   6
BNE          F   D   E
다음 명령        F   D   ×            <- 버림
그다음 명령          F   ×            <- 버림
분기 목표                F   D   E
```

### 과제

1. `sum-one-to-ten`의 두 모델 사이클 수와 CPI를 **손으로 계산**한 뒤 실행 결과와 비교한다.
2. 1부터 100까지 더하도록 바꾸면 두 모델의 CPI는 각각 어떻게 변하는가? 예측 → 실행 → 비교.
3. **반복문 펼치기(loop unrolling)**: 반복 한 번에 두 수를 더하도록 프로그램을 바꾼다(r1 = 10 유지, 짝수 개이므로 가능). 실행 명령 수, 성립 분기 수, 총 사이클, CPI가 각각 어떻게 바뀌는가?
   - 총 사이클이 줄었다면 그 이유를 본문 09절 공식(명령어 수 × CPI ÷ 클록)의 어느 항이 바뀌었는지로 설명한다.
   - 순차 실행 모델에서는 CPI가 바뀌지 않는다. 그런데도 총 사이클이 줄어드는 이유는 무엇인가?

### 이 모델이 무시한 것

이 모델은 일부러 단순하다. 다음은 **반영하지 않았다.** 실제 CPU에서 이것들이 어떤 영향을 주는지는 이후 차시에서 측정한다.

- 데이터 의존성: `ADD r2, r2, r0`는 바로 앞 `ADDI`의 결과 r0이 필요하다 → Lab 4
- 메모리 지연: `LOAD`/`STORE`가 항상 1사이클 → 다음 차시 "메모리는 공간이 아니라 비용이다"
- 분기 예측기, 비순차 실행, 여러 명령 동시 발행(superscalar) → "같은 ARM, 다른 성능"

## 확장 과제 (선택)

`MUL` 명령(rd ← rs1 × rs2)을 추가한다.

1. `Opcode`에 새 opcode 값을 추가한다.
2. `OPERAND_LAYOUTS`에 피연산자 형식을 추가한다.
3. `ToyCpu.execute()`에 실행 규칙을 추가한다. 빠뜨리면 `InvalidInstructionError`가 발생한다.
4. `test_toy_cpu.py`에 테스트를 추가한다. 기존 `test_unknown_mnemonic_reports_line_number`는 `MUL`을 "모르는 명령"의 예로 쓰고 있으므로 다른 니모닉으로 바꿔야 한다. **테스트가 왜 깨졌는지 설명할 수 있어야 한다.**
5. 실제 CPU에서 곱셈은 덧셈보다 여러 사이클이 걸린다. 사이클 모델에 반영하려면 무엇을 바꿔야 하는가?

## 검증

차시 폴더(`01-cpu-executes-instructions`)에서:

```bash
python3 -m unittest discover -s lab2-toy-cpu -v
```

테스트는 정상 실행, 인코딩 규칙, 잘못된 입력 거부(알 수 없는 opcode, 범위를 벗어난 레지스터·주소), 무한 반복 차단, 사이클 모델을 검증한다. 코드를 고친 뒤에는 반드시 다시 실행한다.
