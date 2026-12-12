# Lab 2 · 프로세스의 메모리 지도

**핵심 질문: 내 프로그램의 코드, 전역 변수, Heap, Stack은 주소 공간의 어디에 있는가?**

본문 03~05절의 그림(Code / Data / Heap / Stack)을 **내 장비에서 실제 주소로** 다시 그린다.
[`memory_map.c`](memory_map.c)는 각 영역에 놓인 대상의 주소를 모아 높은 주소부터 정렬해 출력한다.

| 대상 | 예상 영역 |
| --- | --- |
| `main`, `add` 함수 | Code (Text) |
| `READ_ONLY_MESSAGE` (변경 불가 문자열) | 읽기 전용 데이터 (RoData) |
| `initialized_global_counter = 42` | Data |
| `zero_initialized_global_counter` (초기값 없음) | BSS |
| `malloc(64)`, `malloc(4 MiB)` | Heap |
| `main_local`, `add_local` (지역 변수) | Stack |

## 1단계 · 예측 (worksheet 2번)

본문 04절 그림을 보고, 위 대상들을 **높은 주소 → 낮은 주소** 순으로 예상해 적는다.

## 2단계 · 빌드와 실행

```bash
make            # memory_map(-O0), memory_map_O2(-O2) 두 개를 만든다
./memory_map
```

출력은 네 부분이다.

1. **주소 지도:** 대상별 주소, 영역 이름, 바로 아래 대상까지의 거리(바이트)
2. **Stack 프레임:** `main → calculate → add` 순서로 호출할 때 각 함수 지역 변수의 주소
3. **운영체제가 보는 메모리 영역 목록**
   - Linux: `/proc/self/maps` — 커널이 관리하는 이 프로세스의 실제 매핑 목록
   - Windows: `[Windows VirtualQuery]` — 사용 중인 영역마다 주소 범위, 크기, 권한(`r-x`, `rw-` 등), 종류(`image`/`mapped`/`private`), 모듈 이름을 출력하고, 지도 대상이 들어 있는 영역에는 `<- 대상 이름`을 붙인다
4. 지도의 거리 중 아주 큰 값(수 TB)은 두 영역이 주소 공간에서 **멀리 떨어져 있다**는 뜻이다. 그 사이는 대부분 비어 있다(매핑되지 않음).

> Windows(MSYS2)에서는 `.\memory_map.exe`로 실행한다. 공통 사항은 [1장 README의 "Windows에서 실행하기"](../../../README.md#windows에서-실행하기)를 본다.

## 3단계 · 관찰

### 3-A. 지도와 본문 그림 비교

- 예측한 순서와 실제 순서가 같은가? 다르다면 어떤 대상인가?
- `malloc(64)`와 `malloc(4 MiB)`가 서로 가까이 있는가? `/proc/self/maps`에서 각각 어느 줄의 주소 범위에 들어가는지 찾는다.
  - 힌트: glibc의 `malloc`은 큰 요청을 `[heap]`이 아닌 별도 매핑(mmap)으로 처리하기도 한다. **"Heap"은 하나의 연속된 칸이 아닐 수 있다.**
- `/proc/self/maps`의 권한 열(`r-xp`, `rw-p`, `r--p`)을 보고, Code 영역은 쓰기가 가능한지, Stack은 실행이 가능한지 확인한다.
- `[stack]` 줄을 찾는다. 다른 영역에 비해 주소가 높은가 낮은가?
- **Windows에서는** `<- malloc(64 bytes)`와 `<- malloc(4 MiB)`가 붙은 줄을 비교한다. 같은 영역인가? 크기는 각각 얼마인가?
  - `function main`이 있는 영역의 권한은 `r-x`인가? `initialized_global_counter`가 있는 영역의 `rw-c`에서 `c`는 "쓰는 순간 이 프로세스 전용으로 복사(copy-on-write)"라는 뜻이다. 4단계와 연결해 본다.
  - `main_local` 영역 바로 아래의 `guard` 영역은 무엇일까? (힌트: Stack이 더 자라야 할 때 운영체제가 알아채는 경계. Lab 3의 깊은 재귀와 연결된다)

### 3-B. Stack 프레임

- 호출이 깊어질수록(`main → calculate → add`) 지역 변수의 주소가 낮아지는가? 이 시스템의 Stack은 어느 방향으로 자라는가?
- 이웃한 프레임 사이의 거리는 몇 바이트인가? 그 안에 무엇이 들어 있을지 본문 05절 "Stack Frame" 목록과 연결한다.

### 3-C. 최적화하면 Stack 프레임은 어떻게 되는가

```bash
./memory_map_O2
```

- 세 함수의 지역 변수 주소가 여전히 호출 순서대로 감소하는가?
- 감소하지 않는다면, 컴파일러가 `calculate`와 `add`를 `main` 안에 펼쳐 넣었을(inline) 가능성이 있다. 이것이 본문 05절 "지역 변수라는 언어 개념과 실제 Stack 메모리 배치는 항상 1:1 대응하지 않는다"의 실제 사례다.

### 3-D. 실행할 때마다 바뀌는 주소 (ASLR)

```bash
./memory_map | head -12
./memory_map | head -12
```

두 번의 출력에서 어떤 영역의 주소가 바뀌었는가? 주소 공간 배치 무작위화(ASLR)는 공격자가 주소를 예측하기 어렵게 만드는 보안 기능이다.

```bash
cat /proc/sys/kernel/randomize_va_space    # 2 = 전체 무작위화 (일반적인 기본값)
```

**Windows에서는** 다음처럼 비교한다.

```powershell
.\memory_map.exe | Select-Object -First 12
.\memory_map.exe | Select-Object -First 12
(Get-ProcessMitigation -System).ASLR        # 시스템 ASLR 설정 (NOTSET = 운영체제 기본값)
```

Windows는 실행 파일(Code, Data)의 위치를 **부팅할 때 한 번** 정하고, Heap과 Stack은 **실행할 때마다** 바꾼다. 그래서 두 번 실행하면 Code 주소는 같고 Heap·Stack 주소만 바뀐다. Linux 결과와 무엇이 다른지 비교한다.

## 4단계 · 같은 주소, 다른 값 (가상 주소)

본문 03절: "두 프로세스가 같은 가상 주소를 사용해도 서로 다른 물리 메모리에 대응할 수 있다."

터미널 두 개를 열고, ASLR을 **이 프로그램 실행에만** 끄고 실행한다(`setarch -R`은 시스템 설정을 바꾸지 않는다).

```bash
# 터미널 1
setarch "$(uname -m)" -R ./memory_map --tag 111
# 터미널 2 (터미널 1이 Enter를 기다리는 동안)
setarch "$(uname -m)" -R ./memory_map --tag 222
```

- 두 프로세스가 출력한 `initialized_global_counter`의 **주소**는 같은가?
- 그 주소에 담긴 **값**은 각각 무엇인가?
- 터미널 2가 같은 주소에 222를 썼는데, 터미널 1에서 Enter를 눌렀을 때 값이 바뀌었는가?
- 결론: 프로그램이 보는 주소는 **물리 RAM 위치인가, 가상 주소인가?**

`setarch`가 없으면 그냥 실행해도 된다. 주소가 서로 다르게 나오지만 "값이 섞이지 않는다"는 것은 같은 방법으로 확인할 수 있다.

**Windows에서는** `setarch` 없이 PowerShell 창 두 개에서 그대로 실행한다. 3-D에서 본 것처럼 실행 파일 위치는 부팅 동안 같으므로 두 프로세스의 주소가 같게 나온다.

```powershell
# 창 1
.\memory_map.exe --tag 111
# 창 2 (창 1이 Enter를 기다리는 동안)
.\memory_map.exe --tag 222
```

Heap·Stack까지 실행마다 같은 위치로 고정해 보고 싶다면, 이 실행 파일만 ASLR을 끄고 빌드한다(시스템 설정은 바꾸지 않는다).

```powershell
gcc -std=c11 -O0 memory_map.c '-Wl,--disable-dynamicbase' -o memory_map_fixed
.\memory_map_fixed.exe | Select-Object -First 12     # 두 번 실행해 비교한다
```

## 생각해 볼 것

1. Data와 BSS를 굳이 나누는 이유는 무엇일까? (힌트: 실행 파일에 "0이 아닌 초기값"과 "모두 0"을 저장하는 비용을 비교한다. `size ./memory_map` 명령의 `data`, `bss` 열도 본다)
2. Lab 3에서 일부러 일으킬 "NULL 주소 쓰기"는 왜 반드시 실패할까? `/proc/self/maps`(Windows는 `[Windows VirtualQuery]` 목록)에 주소 0 근처가 있는지 확인한다.
