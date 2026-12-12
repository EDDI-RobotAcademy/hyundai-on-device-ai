# 포인터는 왜 위험하면서 강력한가 — 실습

**1장 Computing Foundations · 모듈 3 코드는 추상적이지만, 비용은 물리적이다 · 4시수**

> 본문에서 "포인터를 안전하게 사용하려면 **주소·범위·수명**을 함께 확인해야 한다"를 배웠다.
> 실습에서는 **C 코드 조각의 출력과 컴파일 결과를 예측하고 실제로 빌드해 확인하며(Lab 1, 2, 4), 포인터·배열·동적 할당·구조체를 다루는 함수를 계약에 맞게 작성하고 점검기로 검증하고(Lab 1~4), 컴파일러 경고와 AddressSanitizer가 무엇을 잡고 무엇을 놓치는지 직접 본다(Lab 3).**

## 학습 목표

실습을 마치면 다음을 **근거와 함께** 설명할 수 있다.

1. 값과 주소, `&`와 `*`, 포인터 변수와 가리키는 대상을 구별하고, C의 함수 인자가 언제나 값(주소도 값)으로 전달된다는 것을 코드로 보일 수 있다. (Lab 1)
2. 출력 매개변수로 결과를 돌려주는 함수를 작성하고, 실패할 때 출력을 바꾸지 않는 계약을 지킬 수 있다. (Lab 1)
3. 배열과 포인터의 차이(`sizeof`, 함수 매개변수), 포인터 연산의 요소 단위, 끝 바로 뒤 포인터를 설명하고, "시작 주소 + 요소 수"로 경계를 지키는 함수를 작성할 수 있다. (Lab 2)
4. 저장 기간과 수명을 구별하고, NULL 역참조·경계 밖 접근·해제 후 사용·이중 해제·초기화하지 않은 읽기·끝난 지역 변수 접근을 재현하며, 경고와 sanitizer가 각각 무엇을 잡는지 표로 보일 수 있다. (Lab 3)
5. 동적 할당한 자원의 소유권·해제 책임·실패 경로를 계약으로 정하고 지키는 모듈을 작성할 수 있다. (Lab 3)
6. 구조체의 패딩과 정렬을 측정하고, 구조체 포인터·`->`·`const`로 원본을 다루며, 구조체의 원시 바이트를 통신 형식으로 쓰면 안 되는 이유를 설명할 수 있다. (Lab 4)

## 작업 분류

| 항목 | 내용 |
| --- | --- |
| Task Profile | Foundation Lab (C 메모리, 포인터, 구조체) |
| Runtime Profile | Linux/SBC (Raspberry Pi OS, Jetson Linux)의 GCC/Clang, C11. Windows PC(MSYS2 UCRT64)에서도 sanitizer를 뺀 모든 것이 동작한다 |
| 도구 | C 컴파일러(GCC 또는 Clang), `make`, Python 3.10+ (예측 도구·경고 조사·단위 테스트. 표준 라이브러리만 쓴다) |
| 물리 장비 | 사용하지 않는다. 본문 23절의 센서 값은 가상 입력이다 |
| 의도적 결함 코드 | Lab 3 `pointer_faults.c`만. 파일 머리와 README에 표시했다. 학습자 연습 파일과 점검기에는 없다 |
| 학습자 코드 실행 | 점검기는 학습자의 C 파일을 함께 빌드해 실행한다. 학습자 코드가 잘못되면 점검기 프로세스가 멈출 수 있다 (그 자체가 결과다) |
| 정답 | 연습 파일의 정답 파일은 없다. 점검기와 단위 테스트가 기대값을 확인한다 |
| 온도 규칙 | 본문 23절의 −40~125 °C, 30 °C 주의, 40 °C 위험은 **학습용 임의 규칙**이다. 실제 장비 사양이나 안전 기준이 아니다 |

## 시간표 (1시수 = 50분 기준)

| 시수 | 내용 | 산출물 |
| --- | --- | --- |
| 1 | 본문 01~09절 복습 → **Lab 1** 예측·확인, 연습 문제 | worksheet 1번, `pointer_exercises.c` |
| 2 | 본문 10~12절 복습 → **Lab 2** 예측·확인, 연습 문제 | worksheet 2번, `array_exercises.c` |
| 3 | 본문 13~17절 복습 → **Lab 3** 경고 조사, 결함 실행, 연습 문제 | worksheet 3번, `sample_buffer.c` |
| 4 | 본문 18~26절 복습 → **Lab 4** 예측·확인, 메모리 배치, 연습 문제 → 본문 25~27절 정리 | worksheet 4·5번, `sensor.c` |

## 실습 목록

| Lab | 폴더 | 핵심 질문 | 작성할 파일 |
| --- | --- | --- | --- |
| 1 | [`lab1-pointer-basics`](lab1-pointer-basics/) | 함수가 바깥의 변수를 바꾸려면 무엇을 넘기고, 무엇이 복사되는가? | `pointer_exercises.c` |
| 2 | [`lab2-arrays-and-bounds`](lab2-arrays-and-bounds/) | 시작 주소만 받은 함수는 어디까지 읽어도 되는지 어떻게 아는가? | `array_exercises.c` |
| 3 | [`lab3-lifetime-and-tools`](lab3-lifetime-and-tools/) | 컴파일되고 "잘 도는" 포인터 코드는 안전한가? 어떤 도구가 무엇을 잡는가? | `sample_buffer.c` |
| 4 | [`lab4-struct-and-sensor`](lab4-struct-and-sensor/) | 구조체는 메모리에 어떻게 놓이고, 함수는 그것을 어떻게 안전하게 바꾸는가? | `sensor.c` |

각 Lab의 연습은 같은 순서로 진행한다: `<도구>.py predict N`으로 예측 → `reveal N`으로 확인 → 헤더(`.h`)의 계약을 읽고 `.c`를 작성 → `make check`.
기록은 [`worksheet.md`](worksheet.md)를 복사해 본인 이름의 파일로 작성한다. 연습 파일 네 개와 worksheet를 제출한다. 빌드한 실행 파일은 `make clean`으로 지우고 저장소에 올리지 않는다.

## 준비 사항

| 도구 | 확인 명령 | 사용 Lab |
| --- | --- | --- |
| C 컴파일러 | `gcc --version` 또는 `clang --version` | 1~4 |
| make | `make --version` | 1~4 |
| Python 3.10+ | `python3 --version` | 1~4 (예측 도구), 3 (경고 조사) |
| AddressSanitizer | Linux의 GCC/Clang에 보통 포함된다. `make -C lab3-lifetime-and-tools pointer_faults_asan`이 빌드되는지 | 3 |

**검증한 환경:** Windows PC의 MSYS2 UCRT64 GCC 16.2.0과 Clang 23.1.6, GNU make, Python 3.12.16. Raspberry Pi OS·Jetson Linux(AArch64)와 AddressSanitizer에서는 아직 실행하지 않았다.

| 차이 | 영향 |
| --- | --- |
| Windows(LLP64)와 Linux(LP64) | `sizeof(long)`이 4와 8로 다르다 (Lab 1 2-4). 나머지 크기는 두 환경에서 보통 같다 |
| 컴파일러 종류·버전 | 경고·오류의 종류와 문구가 다르다 (Lab 1 2-5, Lab 2 3-2, Lab 3 경고 조사표). 자기 결과를 기록한다 |
| Windows의 MSYS2 UCRT64 | sanitizer 런타임이 없어 `*_asan`, `check-asan` 빌드가 실패한다. 설치하지 말고 타깃 장비에서 실행하거나 NOT RUN으로 기록한다 |
| macOS | 링커가 `--wrap`을 지원하지 않아 Lab 3 `make check`가 실패한다 |

컴파일러가 없으면 임의로 설치하지 말고 강사에게 알린다. Windows PC에서는 `python3` 대신 `python`을 쓰고, 한글이 깨지면 [1장 README](../../README.md#windows에서-실행하기)의 설정을 따른다.

## 검증 방법

| 검증 | 명령 (이 폴더에서) | 통과 기준 |
| --- | --- | --- |
| Lab 1 단위 테스트 | `python3 -m unittest discover -s lab1-pointer-basics -v` | 모든 테스트 OK |
| Lab 2 단위 테스트 | `python3 -m unittest discover -s lab2-arrays-and-bounds -v` | 모든 테스트 OK |
| Lab 3 단위 테스트 | `python3 -m unittest discover -s lab3-lifetime-and-tools -v` | 모든 테스트 OK (결함 시나리오는 실행하지 않는다) |
| Lab 4 단위 테스트 | `python3 -m unittest discover -s lab4-struct-and-sensor -v` | 모든 테스트 OK |
| 연습 점검 | 각 Lab에서 `make check` | 모두 통과, 종료 코드 0 |
| 결함 예제 (Linux) | `make -C lab3-lifetime-and-tools && lab3-lifetime-and-tools/pointer_faults_asan correct` | ASan 보고 없이 종료 상태 0 |

단위 테스트는 C 코드를 임시 폴더에서 빌드한다. 컴파일러가 없으면 해당 테스트를 건너뛴다(skip). 학습자의 연습 파일이 비어 있어도 통과한다. 테스트 안의 정답 구현에 결함을 하나씩 넣어 점검기가 잡는지도 확인한다.

## 본문과의 연결

| 본문 절 | 실습 |
| --- | --- |
| 01 왜 C를 배우는가 | 전체 |
| 02 가장 작은 C 프로그램 | Lab 1 1-1 |
| 03 값과 주소 | Lab 1 1구역 |
| 04~05 포인터, `&`와 `*` | Lab 1 1-2 ~ 1-7 |
| 06 포인터로 원본 바꾸기 | Lab 1 1-5, `swap_values`, `clamp_in_place` |
| 07 포인터의 자료형과 크기 | Lab 1 2구역 |
| 08~09 값 전달, 주소 전달, NULL 확인 | Lab 1 3구역, `divide_with_remainder` |
| 10~11 배열, 배열과 포인터 | Lab 2 1구역 |
| 12 포인터 연산, 끝 바로 뒤 | Lab 2 2·3구역, `reverse_samples` |
| 13 저장 기간과 수명 | Lab 3 `dangling-local` |
| 14 malloc과 free, `values = NULL` | Lab 3 `correct`, `uninitialized-heap`, `use-after-free-alias`, `sample_buffer` |
| 15 Use-After-Free, 정의되지 않은 동작 | Lab 3 `use-after-free-alias` |
| 16 네 가지 대표 사례 | Lab 3 전체, Lab 2 경계 표시값 |
| 17 경고와 AddressSanitizer | Lab 3 `warning_survey.py`, `pointer_faults_asan`, `check-asan` |
| 18~19 구조체, `.` 접근 | Lab 4 1구역 |
| 20 패딩과 정렬 | Lab 4 2구역, `make layout` |
| 21 `->` | Lab 4 3구역, `find_hottest_sensor` |
| 22 `const` | Lab 4 3-5, 3-6, 연습 함수의 `const` 매개변수 |
| 23 센서 상태 갱신 | Lab 4 `update_sensor` (NaN 사례 추가) |
| 24 임베디드에서 포인터가 필요한 이유 | Lab 2 생각해 볼 것 3, Lab 3 `sample_buffer` |
| 25 주소·범위·수명 | worksheet 5번 Q2 |
| 26 개념 확인 | Lab 4 3-7, worksheet 5번 Q1 |

## 이전·다음 차시와의 연결

- **모듈 1 · 2차시**("메모리는 공간이 아니라 비용이다")의 Lab 1 주소·엔디언, Lab 3 메모리 오류와 sanitizer를 이번에는 포인터가 여러 개일 때, 구조체를 복사할 때, 지역 변수의 수명이 끝났을 때로 넓혔다.
- **모듈 3 · 6·7차시**에서 NumPy 배열의 ROI와 `saved = first`가 같은 메모리를 공유했다. 이번 Lab 4 1-5(구조체 안의 포인터 복사)와 Lab 3 `use-after-free-alias`가 C에서의 같은 현상이다.
- **다음 차시 [비트 하나가 하드웨어를 움직인다](../09-bits-move-hardware/README.md)** 에서는 Lab 4 `make layout`에서 본 바이트를 비트 연산(`&`, `|`, `^`, `<<`, `>>`)으로 직접 꺼내고 조립해, 구조체가 아닌 정해진 형식으로 센서 데이터를 다룬다.
