# Lab 1 · 장비의 신원 카드: ISA → CPU 코어 → SoC → 보드

**핵심 질문: "이 장비는 ARM이다"라는 말은 네 단계 중 어디까지를 알려 주는가?**

본문 01~04절의 네 단계를 내 장비가 스스로 보고하는 정보로 하나씩 채운다. 1차시 Lab 3에서는 ISA와 코어 이름까지 봤다. 이번에는 **같은 ARMv8 안의 기능 차이**와 **SoC·보드**까지 내려간다. 모든 명령은 읽기 전용이다.

| 단계 | 질문 | 어디서 확인하는가 |
| --- | --- | --- |
| ① ISA | 어떤 명령 규칙을 따르는가 | `uname -m`, cpuinfo `CPU architecture`, `Features` |
| ② CPU 코어 | 그 명령을 어떤 설계로 실행하는가 | cpuinfo `CPU implementer`, `CPU part` |
| ③ SoC | 칩 안에 무엇이 통합되어 있는가 | device-tree `compatible` (뒤쪽 항목) |
| ④ 보드 | 실제 제품은 무엇인가 | device-tree `model`, `compatible` (앞쪽 항목) |

## 1단계 · 예측 (worksheet 1번)

본문 05~07절 표를 보고 Raspberry Pi 4와 Jetson Orin Nano의 네 단계를 먼저 적는다. 특히 다음을 예측한다.

- 두 장비의 `Features` 목록은 같을까? 다르다면 어느 쪽에 더 많을까?
- `atomics`(ARMv8.1)와 `asimddp`(ARMv8.2 dot product)는 각각 어느 장비에 있을까?

## 2단계 · 내 장비 실행

```bash
python3 arm_identity.py
```

[`arm_identity.py`](arm_identity.py)가 출력하는 다섯 부분을 worksheet에 옮긴다.

- **[① ISA]** `aarch64`인가? `CPU architecture: 8`은 "ARMv8 계열"까지만 알려 준다. 8.0인지 8.2인지는 알려 주지 않는다.
- **[② CPU 코어]** part 번호로 찾은 코어 이름과 개수. 서로 다른 코어가 섞여 있으면 줄이 나뉜다.
- **[③ SoC / ④ 보드]** device-tree 문자열. 앞쪽은 보통 보드, 뒤쪽은 SoC다.
- **[ISA 확장]** 기능마다 처음 등장한 아키텍처 버전과 의미. **이 목록이 "같은 ARMv8"의 실제 차이**다.

보완 명령(있는 것만):

```bash
free -h                         # RAM 용량: SoC 밖의 보드·모듈 부품 (본문 04절)
getconf LONG_BIT                # 사용자 프로그램이 64비트인가
dpkg --print-architecture       # 설치된 패키지의 ISA (arm64 / armhf)
cat /etc/nv_tegra_release       # Jetson: Jetson Linux(L4T) 버전 (본문 09절 ⑥ 드라이버와 런타임)
```

`uname -m`이 `aarch64`인데 `dpkg --print-architecture`가 `armhf`라면? 커널은 64비트, 사용자 프로그램은 32비트인 구성이다. "64비트 장비"라는 말이 무엇을 가리키는지 본문 02절과 연결해 설명한다.

## 3단계 · 반 전체 비교: 두 장비의 기능 차이

장비마다 cpuinfo를 파일로 모은다. **`Serial` 줄은 장비 고유 식별값이므로 제외한다.**

```bash
grep -v '^Serial' /proc/cpuinfo > cpuinfo-pi4.txt      # Jetson에서는 cpuinfo-orin-nano.txt
```

두 파일을 한 곳에 모아 비교한다(Windows PC에서도 실행할 수 있다).

```bash
python3 arm_identity.py compare cpuinfo-pi4.txt cpuinfo-orin-nano.txt
python3 arm_identity.py show --cpuinfo cpuinfo-pi4.txt --machine aarch64    # 다른 장비 파일로 신원 카드
```

- 한쪽에만 있는 기능은 무엇인가? 각 기능이 처음 등장한 버전을 보고, 두 코어가 각각 **ARMv8의 몇 번째 버전**까지 구현했는지 추정한다.
- 이 차이 때문에 "ARM용으로 빌드한 프로그램이 다른 ARM 장비에서 실행되지 않을 수 있다"(본문 07절)는 일이 생긴다. Lab 2에서 직접 확인한다.

## Windows PC에서

이 PC는 ARM이 아니고 `/proc`도 없다. `python arm_identity.py`는 안내 문구를 출력하고 종료 코드 1로 끝난다. 3단계의 `compare`, `show --cpuinfo`는 장비에서 모은 파일로 그대로 실행할 수 있다. 내 PC의 ISA·코어 정보는 [1장 README의 "Windows에서 실행하기"](../../../README.md#windows에서-실행하기) 표의 명령으로 확인해 비교 대상으로 적는다.

## 도구의 한계

- 코어 이름 표는 Arm Ltd.가 설계한 주요 코어만 담았다. 표에 없으면 "표에 없음"과 번호를 출력한다. 추측하지 않고 제조사 Technical Reference Manual에서 찾는다.
- `Features` 의미 표는 학습용 요약이다. 정확한 정의는 Arm Architecture Reference Manual과 Linux 커널 문서(arm64 ELF hwcaps)를 따른다.

## 검증

```bash
python3 -m unittest discover -s . -v
```

테스트는 **합성 cpuinfo 문자열**로 코어 이름 판정, 이종 코어 묶음, 공통 기능 계산, `Serial` 미출력, 잘못된 입력·과대 파일 거부를 확인한다.
