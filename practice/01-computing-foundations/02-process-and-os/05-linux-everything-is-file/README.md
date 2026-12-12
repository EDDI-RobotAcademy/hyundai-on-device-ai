# 리눅스는 모든 것을 어떻게 다루는가 — 실습

**1장 Computing Foundations · 모듈 2 프로세스는 뛰고, OS는 판을 짠다 · 4시수**

> 본문에서 "리눅스에서 가장 중요한 것은 명령어를 많이 외우는 일이 아니다. 무엇이 어디에 있고, 누가 접근할 수 있으며, 어떤 명령이 시스템에 영향을 주는지 이해하는 일이다"를 배웠다.
> 실습에서는 **경로가 해석되는 과정과 쉘의 역할을 확인하고(Lab 1), 파일을 만들고 출력을 보내는 명령을 실제로 써서 점검받고(Lab 2), 권한 판단 규칙을 모형과 실제 커널로 비교하고(Lab 3), 일반 파일·가상 파일·장치 파일·파일 디스크립터를 구분한다(Lab 4).**

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. 절대 경로와 상대 경로(`.`, `..`, `~`)를 손으로 해석하고, `/`·`/root`·`~`를 구분할 수 있다. (Lab 1)
2. 터미널·쉘·커널의 역할을 나누고, `cd`가 쉘 내장 명령이어야 하는 이유를 프로세스로 설명할 수 있다. (Lab 1)
3. `mkdir`, `cp`, `mv`, `>`, `>>`, `|`, `2>`로 원하는 상태를 만들고, stdout과 stderr가 다른 통로임을 보일 수 있다. (Lab 2)
4. `rwx` 숫자·문자 변환을 하고, 소유자·그룹·기타 중 한 범주만 적용되는 규칙, 디렉터리 x의 의미, 삭제가 부모 디렉터리로 판단되는 이유를 설명할 수 있다. (Lab 3)
5. `Permission denied`를 만났을 때 `sudo`나 `chmod 777` 대신 원인을 순서대로 좁힐 수 있다. (Lab 3, 4)
6. 일반 파일, 디렉터리, 심볼릭 링크, 장치 파일, `/proc`·`/sys` 가상 파일을 관찰로 구분하고, 파일 디스크립터 번호가 배정되는 규칙을 보일 수 있다. (Lab 4)

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Lab 1·3은 Foundation Lab(경로·권한 모형). Lab 2·4는 명령 실습과 관찰의 작은 Experiment |
| Runtime Profile | Linux/SBC (Raspberry Pi OS, Jetson Linux). Windows x86-64 호스트는 MSYS2 bash로 연습·비교 |
| 물리 장비 구동 | 없음. 장치 파일은 권한만 보고 열지 않는다 |
| 권한·시스템 설정 | 일반 사용자 권한만 쓴다. `sudo`, `chown`, 시스템 파일·`/sys` 쓰기를 하지 않는다. `chmod`는 `~/linux-foundations-demo` 안의 내가 만든 파일에만 쓴다 |
| 삭제 | `rm -r`, `rm -rf`를 쓰지 않는다. 실습 폴더는 수업이 끝나도 남겨 두고 강사 안내에 따라 정리한다 |
| 개인정보 | `id`, `ls -l` 출력에 사용자 이름·그룹이 나온다. worksheet에는 그룹 이름과 숫자 구조만 남기고 장비 호스트 이름은 적지 않는다 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 01~07절 복습 → **Lab 1** 경로 해석, 쉘 내장 명령, 작업 디렉터리 | worksheet 1번 |
| 2 | 본문 08~10, 16, 17절 복습 → **Lab 2** 파일 조작, 리다이렉션, 파이프, 점검 | worksheet 2번 |
| 3 | 본문 11~15절 복습 → **Lab 3** 권한 모형, 실제 커널 비교 | worksheet 3번 |
| 4 | 본문 18~21절 복습 → **Lab 4** 파일 종류, fd, 장치 권한 → 오해·개념 확인 | worksheet 4·5번 |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 언어·도구 |
| --- | --- | --- | --- |
| 1 | [`lab1-paths-and-shell`](lab1-paths-and-shell/) | 이 경로는 어디이고, cd는 누가 하는가? | Python, bash |
| 2 | [`lab2-streams-and-files`](lab2-streams-and-files/) | 출력은 어디로 가고, 내가 만든 상태는 맞는가? | bash, Python 점검기 |
| 3 | [`lab3-permissions`](lab3-permissions/) | 누가 무엇을 할 수 있는가? | Python 모형, bash |
| 4 | [`lab4-file-kinds-and-descriptors`](lab4-file-kinds-and-descriptors/) | 이 "파일"의 정체는 무엇인가? | Python, `/proc`, `/dev` |

기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다.

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| Python 3.10+ (표준 라이브러리만 사용) | `python3 --version` | 1~4 |
| bash, coreutils (`ls`, `cp`, `mv`, `stat`, `df`, `du`), `grep`, `file` | `bash --version`, `ls --version` | 1~4 |
| `v4l2-ctl` (있으면) | `v4l2-ctl --version` | 4 |

설치되지 않은 도구는 임의로 설치하지 말고 강사에게 알린다. 해당 단계는 worksheet에 **NOT RUN(사유)** 으로 기록한다. Windows PC에서의 차이는 각 Lab README의 "Windows PC에서"와 [1장 README](../../README.md#windows에서-실행하기)를 본다.

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-paths-and-shell -v` | 모든 테스트 OK |
| Lab 2 단위 테스트 | `python3 -m unittest discover -s lab2-streams-and-files -v` | 모든 테스트 OK (Linux에서는 건너뜀 없음) |
| Lab 2 실습 점검 | `python3 lab2-streams-and-files/camera_log.py check` | 8/8 PASS, 종료 코드 0 |
| Lab 3 단위 테스트 | `python3 -m unittest discover -s lab3-permissions -v` | 모든 테스트 OK (Linux 일반 계정에서는 실제 커널 비교 포함) |
| Lab 4 단위 테스트 | `python3 -m unittest discover -s lab4-file-kinds-and-descriptors -v` | 모든 테스트 OK |

장치 목록과 그룹에는 정답이 없다. **장비·배포판·연결된 장치를 함께 기록하는 것**이 통과 기준이다.

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01 파일 중심 인터페이스 | Lab 4-A (일반·가상·장치 파일) |
| 02 하나의 `/` 트리, 주요 디렉터리 | Lab 1-A `/bin` 링크, Lab 4-A 기본 목록 |
| 03 `/`와 `/root`와 홈 | Lab 1 해석 질문 1 |
| 04 터미널·쉘·커널 | Lab 1-A `type`, `$$` |
| 05 절대·상대 경로 | Lab 1-B |
| 06 명령·옵션·인자 | Lab 2 전체 |
| 07 `pwd`, `ls`, `cd` 내장 | Lab 1-C |
| 08 `mkdir`, `cp`, `mv`, `rm` | Lab 2 1단계 |
| 09 `cat`, `head`, `tail`, `grep`, `wc`, `file` | Lab 2 4단계 |
| 10 `>`, `>>`, `\|`, stderr | Lab 2 2·3단계, Lab 4-B |
| 11 `rwx`, 소유자·그룹·기타 | Lab 3-A, B |
| 12 디렉터리의 `x`, 삭제와 sticky bit | Lab 3-B, C |
| 13 `chmod 755`, `u+x` | Lab 3-A |
| 14 UID·GID, `id` | Lab 3-C, Lab 4-C |
| 15 `sudo`와 최소 권한 | Lab 3-C 원인 좁히기 |
| 16 메타데이터, inode, 심볼릭 링크 | Lab 2 5단계, Lab 4-A |
| 17 파일시스템, 마운트, `df`·`du`, VFS | Lab 2 5단계 |
| 18 `/dev`, `/proc`, `/sys` | Lab 4-A, C |
| 19 파일 디스크립터 | Lab 4-B |
| 20 Raspberry Pi·Jetson 카메라·권한 | Lab 4-C, Lab 3-B `/dev/video0` |
| 21 오해 | worksheet 5번 Q2 |
| 22 개념 확인 | worksheet 5번 Q1 |

## 이전·다음 차시와의 연결

- **이전 차시 "메모리가 부족하지 않아도 문제가 생긴다"** 에서 읽은 `/proc/self/status`, `/proc/meminfo`, `/sys/fs/cgroup/.../memory.max`가 이번 Lab 4에서 stat 크기 0인 가상 파일로 다시 나온다. 그때 `mprotect`로 바꾼 페이지 권한(r/w/x)과 이번 파일 권한(rwx)은 이름이 같지만 다른 층의 보호다.
- **모듈 2 · 3차시 "하드웨어가 OS를 깨우는 순간"** 의 `strace`에 보였던 `openat` → `read` → `write` → `close`의 숫자 인자가 이번 Lab 4의 파일 디스크립터다.
- **다음 차시 "느린 건 코드인가, 시스템인가 — 프로세스 관찰, 자원 분석"** 에서는 이번에 익힌 `/proc`, `ps`, 파이프 조합으로 CPU·메모리·저장장치 중 무엇이 병목인지 가른다.
