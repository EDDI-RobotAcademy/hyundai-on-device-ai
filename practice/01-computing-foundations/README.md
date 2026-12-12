# 1장 · 될 것과 안 될 것을 가른다 (Computing Foundations)

하드웨어와 운영체제, 코드의 실행 비용을 이해해 **"이 장비에서 이 작업이 될지 안 될지"를 근거로 판단**하는 힘을 기른다.

## 모듈 1 · 성능은 클록보다 구조에서 갈린다 — `01-performance-is-structure`

| 차시 | 폴더 | 제목 | 상태 |
| --- | --- | --- | --- |
| 01 | [`01-cpu-executes-instructions`](01-performance-is-structure/01-cpu-executes-instructions/) | CPU는 생각하지 않는다, 명령을 처리한다 - ISA, Fetch, Decode, Execute | 작성됨 |
| 02 | [`02-memory-is-cost`](01-performance-is-structure/02-memory-is-cost/) | 메모리는 공간이 아니라 비용이다 - Stack, Heap, 주소 체계 | 작성됨 |
| 03 | [`03-why-cache-exists`](01-performance-is-structure/03-why-cache-exists/) | 캐시는 왜 존재하는가 - 지역성, 캐시 계층, 메모리 접근 지연 | 작성됨 |
| 04 | [`04-same-arm-different-performance`](01-performance-is-structure/04-same-arm-different-performance/) | 같은 ARM, 다른 성능 - ARM 아키텍처와 임베디드 SoC | 작성됨 |
| 05 | [`05-measure-not-spec`](01-performance-is-structure/05-measure-not-spec/) | 사양표를 믿지 말고 측정하라 - Raspberry Pi, Jetson 비교 | 작성됨 |
| 06 | [`06-find-the-bottleneck`](01-performance-is-structure/06-find-the-bottleneck/) | 병목을 찾지 못하면 최적화도 없다 - 프로파일링, 성능 검증 스터디 | 작성됨 |

## 모듈 2 · 프로세스는 뛰고, OS는 판을 짠다 — `02-process-and-os`

| 차시 | 폴더 | 제목 | 상태 |
| --- | --- | --- | --- |
| 01 | [`01-program-becomes-process`](02-process-and-os/01-program-becomes-process/) | 프로그램은 언제 프로세스가 되는가 - 프로세스, 스레드, TCB | 작성됨 |
| 02 | [`02-who-takes-cpu-time`](02-process-and-os/02-who-takes-cpu-time/) | CPU 시간은 누가 가져가는가 - 스케줄링, 문맥 교환 | 작성됨 |
| 03 | [`03-hardware-wakes-os`](02-process-and-os/03-hardware-wakes-os/) | 하드웨어가 OS를 깨우는 순간 - 인터럽트, 시스템 콜 | 작성됨 |
| 04 | [`04-virtual-memory`](02-process-and-os/04-virtual-memory/) | 메모리가 부족하지 않아도 문제가 생긴다 - 가상 메모리, 페이지 관리 | 작성됨 |
| 05 | [`05-linux-everything-is-file`](02-process-and-os/05-linux-everything-is-file/) | 리눅스는 모든 것을 어떻게 다루는가 - 파일 시스템, 권한, CLI | 작성됨 |
| 06 | [`06-code-or-system`](02-process-and-os/06-code-or-system/) | 느린 건 코드인가, 시스템인가 - 프로세스 관찰, 자원 분석, 스터디 | 작성됨 |

아래 Windows 표의 "차시"에서 모듈 2는 `M2-01`처럼 적는다.

## 모듈 3 · 코드는 추상적이지만, 비용은 물리적이다 — `03-code-has-physical-cost`

| 차시 | 폴더 | 제목 | 상태 |
| --- | --- | --- | --- |
| 01 | [`01-python-control-flow`](03-code-has-physical-cost/01-python-control-flow/) | 문법을 외우기 전에 흐름을 장악하라 - Python 자료형, 조건, 반복 | 작성됨 |
| 02 | [`02-data-structures`](03-code-has-physical-cost/02-data-structures/) | 데이터 구조가 사고 구조를 결정한다 - 컬렉션, 함수, 스코프 | 작성됨 |
| 03 | [`03-maintainable-code`](03-code-has-physical-cost/03-maintainable-code/) | 동작하는 코드와 유지되는 코드는 다르다 - 모듈, 예외, 테스트 | 작성됨 |
| 04 | [`04-numpy-pandas`](03-code-has-physical-cost/04-numpy-pandas/) | 데이터는 수집보다 해석이 어렵다 - NumPy, Pandas, 배열 연산 | 작성됨 |
| 05 | [`05-visualization`](03-code-has-physical-cost/05-visualization/) | 숫자를 그림으로 바꾸면 무엇이 보이는가 - 데이터 전처리, 시각화 | 작성됨 |
| 06 | [`06-image-is-matrix`](03-code-has-physical-cost/06-image-is-matrix/) | 이미지는 결국 행렬이다 - OpenCV, 이미지 연산, 필터링 | 작성됨 |
| 07 | [`07-frames-and-video`](03-code-has-physical-cost/07-frames-and-video/) | 한 장의 이미지와 연속된 영상은 다르다 - 카메라 입력, 프레임 처리 | 작성됨 |
| 08 | [`08-c-pointers`](03-code-has-physical-cost/08-c-pointers/) | 포인터는 왜 위험하면서 강력한가 - C 메모리, 포인터, 구조체 | 작성됨 |
| 09 | [`09-bits-move-hardware`](03-code-has-physical-cost/09-bits-move-hardware/) | 비트 하나가 하드웨어를 움직인다 - 비트 연산, 센서 인터페이스, 통합 검증 | 작성됨 |

모듈 3의 Windows 표기는 `M3-01`처럼 적는다. M3-01~M3-03은 Python 표준 라이브러리만 써서 Windows에서도 같은 명령으로 실행된다(`python3` → `python`, `cp` → `Copy-Item`). M3-02~M3-07은 M3-01 Lab 2의 도구를, M3-05 Lab 3은 M3-04 Lab 3의 기록을 불러 쓰므로 폴더를 함께 둔다. M3-04부터는 NumPy·pandas가, M3-05부터는 Matplotlib이 필요하다(검증: NumPy 2.5.5, pandas 3.1.2, Matplotlib 3.11.2, [M3-04 README](03-code-has-physical-cost/04-numpy-pandas/README.md#준비-사항), [M3-05 README](03-code-has-physical-cost/05-visualization/README.md#준비-사항)). M3-06부터는 OpenCV(`opencv-python`)가 필요하다(검증: opencv-python 5.1.0.95, [M3-06 README](03-code-has-physical-cost/06-image-is-matrix/README.md#준비-사항)). M3-05~M3-07의 그림·영상은 창을 띄우지 않고 파일로만 저장한다. M3-07은 M3-06 Lab 1의 합성 장면으로 실습 영상을 만들며, 실제 카메라는 Lab 4 `camera_probe.py`에서 강사 안내가 있을 때만 연다. M3-08은 C 실습이라 GCC 또는 Clang과 `make`가 필요하다(검증: MSYS2 UCRT64 GCC 16.2.0, Clang 23.1.6). 예측 도구와 단위 테스트는 Python 표준 라이브러리만 쓰고, Lab 3의 AddressSanitizer 빌드는 Windows에서 실패하므로 타깃 장비에서 실행한다([M3-08 README](03-code-has-physical-cost/08-c-pointers/README.md#준비-사항)). M3-09도 C 실습이며 M3-08 Lab 1의 조각 실행기·점검 틀을 불러 쓰므로 두 폴더를 함께 둔다. I²C 장치와 GPIO 출력은 메모리 안의 가상 객체로 다루고, 실제 장비는 쓰지 않는다([M3-09 README](03-code-has-physical-cost/09-bits-move-hardware/README.md#작업-분류)).

## 공통 실습 환경

- **타깃:** Raspberry Pi 4/5 (Raspberry Pi OS 64-bit), Jetson Orin 계열 (Jetson Linux) — 모두 AArch64.
- **호스트:** x86-64 PC(Linux/WSL2/macOS)도 비교 대상으로 사용할 수 있다. 호스트 결과와 타깃 결과는 분리해 기록한다.
- **도구:** Python 3.10+, GCC 또는 Clang, `make`, `objdump`(binutils). 성능 계수기는 `perf`가 설치된 경우에만 사용한다. 도구 설치는 강사 안내에 따른다.

## Windows에서 실행하기

Windows PC는 **호스트 비교용**이다. 여기서 얻은 숫자는 Raspberry Pi·Jetson 결과로 옮겨 적지 않는다.

### 필요한 환경

| 항목 | 내용 |
| --- | --- |
| C 컴파일러 | **MSYS2 UCRT64**의 GCC 또는 Clang과 `make`, `objdump`. PowerShell에서 `gcc --version`, `make --version`이 실행되어야 한다 |
| Python | Python 3.10+ (python.org 설치본) |
| 지원하지 않음 | Visual Studio(MSVC) — 실습 코드는 GCC/Clang 문법(`__asm__`)과 POSIX API(`clock_gettime`, `pthread`)를 사용한다 |

### README 명령을 Windows용으로 바꾸기

| README 표기 | PowerShell에서 |
| --- | --- |
| `python3 ...` | `python ...` (`python3`는 Microsoft Store 바로가기라 실행되지 않을 수 있다) |
| `./program 인자` | `.\program.exe 인자` (`./program`도 동작한다) |
| `make`, `make clean` | 그대로 사용한다 |

### 한글이 깨질 때

실습을 시작할 때 PowerShell 창마다 한 번 실행한다.

```powershell
chcp 65001                # 콘솔을 UTF-8로: C 프로그램의 한글 출력
$env:PYTHONUTF8 = '1'     # Python을 UTF-8 모드로: 출력을 파이프·파일로 넘길 때
```

### Linux 명령을 Windows에서 대신하기

README의 Linux 명령은 아래 PowerShell 명령이나 도구로 같은 역할을 한다. worksheet에는 **어느 쪽 명령으로 얻은 값인지** 함께 적는다.

| 차시 | Linux | Windows (PowerShell) | 비고 |
| --- | --- | --- | --- |
| 공통 | `uname -m` | `$env:PROCESSOR_ARCHITECTURE` | x86-64 PC는 `AMD64` |
| 공통 | `uname -a` | `[Environment]::OSVersion.VersionString` | |
| 공통 | `nproc` | `$env:NUMBER_OF_PROCESSORS` | 논리 CPU 수 |
| 01 Lab 3 | `lscpu`의 Model name, 코어 수 | `Get-CimInstance Win32_Processor \| Select-Object Name, NumberOfCores, NumberOfLogicalProcessors, MaxClockSpeed` | `MaxClockSpeed`는 기준 클록(MHz) |
| 01 Lab 3 | `/proc/cpuinfo`의 flags (ISA 확장) | `'' \| gcc -march=native -dM -E - \| Select-String '__(SSE4_2\|AVX\|AVX2\|AVX512F\|FMA\|AES)__'` | 컴파일러가 이 CPU에서 켜는 확장 목록이다 |
| 01 Lab 3·4, 03 Lab 2 | `scaling_cur_freq` (현재 클록) | 아래 "현재 클록 확인" | `Win32_Processor`의 `CurrentClockSpeed`는 실제 클록을 따라가지 않으므로 쓰지 않는다 |
| 02 Lab 2 | `/proc/self/maps` | `memory_map`이 Windows에서는 `[Windows VirtualQuery]` 목록을 대신 출력한다 | 지도 대상이 들어 있는 영역에 `<- 대상 이름`이 붙는다 |
| 02 Lab 2 | `randomize_va_space`, `setarch -R` | `(Get-ProcessMitigation -System).ASLR`, `'-Wl,--disable-dynamicbase'`로 빌드 | Lab 2 README의 Windows 안내 참고 |
| 03 Lab 2 | `lscpu -C`, sysfs 캐시 정보 | `python windows_cache_info.py` (Lab 2 폴더) | 단계별 크기, way, 세트 수, 라인 크기, 공유 CPU 수 |
| 03 Lab 4 | `lscpu \| grep Core` | `Get-CimInstance Win32_Processor \| Select-Object NumberOfCores, NumberOfLogicalProcessors` | |
| 04 Lab 1 | `/proc/cpuinfo`, `/proc/device-tree` | `python arm_identity.py compare`, `show --cpuinfo` (장비에서 모은 파일로) | 이 PC 자체는 ARM이 아니다 |
| 04 Lab 2 | `-march=armv8.2-a+dotprod` 빌드 | `make`의 `extended`가 `-march=native`로 빌드된다. `make assembly-cross`로 AArch64 어셈블리 | 같은 원리를 x86 확장으로 관찰 |
| 04 Lab 4-B | thermal_zone, `scaling_cur_freq` | 프로그램은 `n/a`를 출력한다. 위 "현재 클록 확인"을 다른 창에서 실행 | 온도는 대체 수단 없음 |
| 05 Lab 1·3 | 측정 기록의 클록·온도·governor (`/sys/...`) | 기록에 `보고되지 않음`으로 남는다. 클록은 "현재 클록 확인"으로 읽어 worksheet에 적는다 | |
| 05 Lab 2 | `$(nproc)`, `sustained_load` 배경 부하 | `$env:NUMBER_OF_PROCESSORS`, 4차시 `sustained_load.exe` | 대기 해상도가 거칠어 lateness가 ms 단위로 나온다 (Lab 2 README) |
| 06 Lab 1 | `/usr/bin/time -p` | `Start-Process -PassThru -Wait` 후 `TotalProcessorTime`, `ExitTime - StartTime` (Lab 1 README) | `time.process_time` 해상도가 약 15.6 ms로 거칠다 |
| 06 Lab 1·3 | `vmstat 1`, `top` + `1` | `Get-Counter '\Processor(_Total)\% Processor Time','\PhysicalDisk(_Total)\% Disk Time' -SampleInterval 1`, 작업 관리자 논리 프로세서 그래프 | |
| M2-01 Lab 1 | `ps -e -o pid,ppid,stat,comm`, `/proc/<PID>/status` | `Get-CimInstance Win32_Process \| Select-Object ProcessId, ParentProcessId, ThreadCount, Name` | `process_inspector.py inspect`는 Linux 전용. venv의 `python.exe`는 런처라 PPID가 한 단계 더 끼어 보인다 |
| M2-01 Lab 2 | `fork`, `execve`, 좀비(`Z`) | 같은 소스가 `CreateProcess` 경로로 빌드된다 | `fork`·좀비 상태는 Windows에 없다 |
| M2-01 Lab 3 | `ps -L -p <PID> -o pid,tid,stat,comm`, `/proc/<PID>/task` | `(Get-Process -Id <PID>).Threads \| Select-Object Id, ThreadState` | TID는 `GetCurrentThreadId` |
| M2-01 Lab 4 | `ProcessPoolExecutor` (fork) | 그대로 실행. Windows는 `spawn`이라 프로세스 생성 비용이 더 크다 | |
| M2-02 Lab 2 | `/proc/<PID>/status`의 `ctxt_switches`, `ps -eLo ...psr`, `pidstat -w` | 카운터는 `보고되지 않음`. CPU 몫 비교는 그대로 된다. 작업 관리자 세부 정보, `perfmon`의 `Thread\Context Switches/sec` | |
| M2-02 Lab 3·4 | `sched_setaffinity` (CPU 고정) | 프로그램이 `SetProcessAffinityMask`로 자기 자신을 고정한다 | |
| M2-02 Lab 4 | `os.nice`, `ps -o ni` | nice > 0이면 `BELOW_NORMAL` 우선순위 클래스. 작업 관리자 → 세부 정보 → 우선 순위 | Windows는 가중치가 아니라 우선순위 클래스로 동작해 결과가 크게 다르다 (Lab 4 README) |
| M2-03 Lab 2 | `/dev/null`, `/dev/zero`, `syscall(SYS_getpid)` | `WriteFile`/`ReadFile`(`NUL`), `GetCurrentProcessId`(커널에 들어가지 않음) | `strace`가 없어 커널 진입 확인은 할 수 없다 |
| M2-03 Lab 3 | `/proc/interrupts`, `/proc/self/io`, `posix_fadvise` | `Get-Counter '\Processor(_Total)\Interrupts/sec','\Processor(_Total)\DPCs Queued/sec'`. 파일 읽기는 warm 회차만 | 출력 경로에 컴퓨터 이름이 들어가므로 숫자만 기록한다 |
| M2-03 Lab 4 | `signal.pthread_kill`, `kill -INT` | `signal.raise_signal`(C 런타임 경유). 직접 `Ctrl+C`는 된다 | |
| M2-04 Lab 2·4 | `/proc/self/status`(VmSize, VmRSS), `getrusage`, `/proc/meminfo` | `GlobalMemoryStatusEx`, `GetProcessMemoryInfo`(WorkingSetSize, PageFaultCount). 작업 관리자 → 성능 → 메모리 | major fault를 따로 주지 않는다. 읽기만 한 페이지도 작업 집합이 늘어 Linux와 다르다 |
| M2-04 Lab 3 | `fork` + CoW, `mprotect`, `SIGSEGV`의 `si_code` | `FILE_MAP_COPY` 보기, `VirtualProtect`, 자식이 `0xC0000005`로 종료 | CoW 쓰기가 `PageFaultCount`에 세지지 않았다 (Lab 3 README) |
| M2-05 Lab 1·2 | bash, coreutils, `grep` | MSYS2 bash(`C:\msys64\usr\bin\bash.exe`). `~`는 `C:\msys64\home\<사용자>` | `ln -s`는 기본적으로 복사본을 만든다. 여러 줄 스크립트는 파일로 저장해 실행한다 |
| M2-05 Lab 3 | `chmod`, `ls -l`, `id` | 파일 속성 → 보안 탭, `icacls`(읽기만) | NTFS는 ACL을 쓴다. MSYS2의 `chmod`는 권한을 흉내만 낸다 (Lab 3 README 표) |
| M2-05 Lab 4 | `/proc/self/fd`, `/dev/video*` | fd 번호 관찰은 그대로 된다. 카메라는 장치 관리자 | |
| M2-06 Lab 1·4 | `/proc/<PID>/stat`, `status`, `io` | `GetProcessTimes`, `K32GetProcessMemoryInfo`, `GetProcessIoCounters` (상태 문자·문맥 교환 없음) | 가상환경 `python.exe`는 실행기라 자식을 기반 인터프리터로 띄운다 (Lab 1 README) |
| M2-06 Lab 2 | `/proc/stat`, `/proc/loadavg`, `/proc/vmstat`, `vmstat`, `free` | `GetSystemTimes` (us·sy·id만), 작업 관리자 → 성능 | Load Average, r, b, wa, si/so는 `-` |

**현재 클록 확인** (기준 클록 × 현재 성능 비율). 측정 프로그램을 실행하는 동안 다른 PowerShell 창에서 실행한다.

```powershell
$baseClockMhz = (Get-CimInstance Win32_Processor).MaxClockSpeed
$performancePercent = (Get-Counter '\Processor Information(_Total)\% Processor Performance').CounterSamples.CookedValue
[math]::Round($baseClockMhz * $performancePercent / 100)    # 현재 클록 추정값 (MHz). 터보 동작 중이면 기준 클록보다 크다
```

### Windows에서 할 수 없는 단계

| 차시 | 단계 | 이유 |
| --- | --- | --- |
| 02 | Lab 3 AddressSanitizer 빌드 (`make` 중 ASan 대상 실패) | MSYS2 UCRT64 GCC에는 ASan 런타임이 없다. 타깃 장비나 WSL2에서 실행하고, 하지 못했다면 worksheet에 **NOT RUN (Windows 호스트)** 으로 기록한다 |
| 전체 | Raspberry Pi·Jetson의 실제 측정값 | Windows PC 결과로 대신할 수 없다 |
| 04, 05, 06 | `vcgencmd`, `nvpmodel`, `tegrastats` | Raspberry Pi·Jetson 전용 도구다. 06 `throttled_flags.py`는 값을 직접 넣어 해석 연습만 한다 |
| 06 | Lab 3 `perf stat`, `perf record` | Linux 전용. Windows 대체 도구(AMD uProf, VTune 등)는 이 과정에서 설치하지 않는다 → **NOT RUN (Windows 호스트)** |
| M2-01 | Lab 2 `fork`/`execve`/좀비 관찰, Lab 3 `make tsan` | `fork`·좀비는 Linux 개념이고, MSYS2 UCRT64에는 ThreadSanitizer 런타임이 없다 → 타깃 장비에서 실행하거나 **NOT RUN (Windows 호스트)** |
| M2-02 | Lab 2 문맥 교환 카운터, Lab 4 Linux nice 가중치 몫 | `/proc`과 nice는 Linux 전용이다. Windows 결과는 비교용으로만 기록한다 → 카운터·가중치 몫은 **NOT RUN (Windows 호스트)** |
| M2-03 | Lab 2-B·C `strace`, Lab 3-A 인터럽트 줄별 증가, Lab 3-B cold 회차·`read_bytes` | `strace`, `/proc`, `posix_fadvise`는 Linux 전용이다 → **NOT RUN (Windows 호스트)**. 시스템 전체 인터럽트 비율만 성능 카운터로 본다 |
| M2-04 | Lab 2 major fault·공용 0 페이지, Lab 3 `fork` CoW·`si_code`, Lab 4 `free`/`available`·cgroup·PSS·`vmstat` | Linux 전용 → **NOT RUN (Windows 호스트)**. Windows 대체 결과는 비교용으로만 기록한다 |
| M2-05 | Lab 2 심볼릭 링크, Lab 3-C 실제 권한 거부, Lab 4 `/proc`·`/sys` 가상 파일·`/proc/self/fd`·장치 권한 | 개발자 모드가 꺼진 Windows는 링크를 만들 수 없고, NTFS는 Unix 권한 비트를 쓰지 않으며, `/proc`·`/dev`가 없다 → **NOT RUN (Windows 호스트)** |
| M2-06 | Lab 1 R·S·T·Z 상태와 `ps`·`top`, Lab 2 Load Average·r·b·wa·si/so·`free`·`iostat`·`ss`, Lab 4 `top`·`vmstat`·`pidstat`·`tegrastats` | Windows에는 이 상태·카운터·도구가 없다 → **NOT RUN (Windows 호스트)**. CPU 시간·사용률·RSS·쓰기량은 Windows API로 비교용 기록 |
| M3-08 | Lab 3 `pointer_faults_asan`, `make check-asan` | MSYS2 UCRT64에는 ASan·UBSan 런타임이 없다(`cannot find -lasan`) → 타깃 장비에서 실행하거나 **NOT RUN (Windows 호스트)**. 일반 빌드와 `make check`는 동작한다 |

Windows에서 **결과가 다른** 단계도 있다. 2차시 Lab 3에서 leak, use-after-free, heap-overflow는 아무 오류 없이 끝나고, double-free·잘못된 주소·깊은 재귀는 `Segmentation fault` 대신 `0xC0000374`, `0xC0000005`, `0xC00000FD` 같은 종료 코드로 끝난다. "아무 일 없이 끝났다"가 "버그가 없다"는 뜻이 아님을 확인하는 것이 그 실습의 목적이다.
