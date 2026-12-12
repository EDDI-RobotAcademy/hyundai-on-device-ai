# Lab 4 · 메모리가 충분해도 비용은 생긴다

**핵심 질문: RAM이 넉넉한데 왜 느리고, 왜 메모리가 부족해지는가?**

본문 11절 "메모리의 네 가지 비용" 중 두 가지를 숫자로 확인한다.

| 실습 | 비용 | 본문 | 언어 |
| --- | --- | --- | --- |
| 4-A [`access_pattern.c`](access_pattern.c) | **접근 비용**: 같은 데이터를 어떤 순서로 읽는가 | 11 | C |
| 4-B [`image_buffer_cost.py`](image_buffer_cost.py) | **용량 비용**: 같은 데이터를 몇 번 복사하고 얼마나 오래 보관하는가 | 10, 12 | Python |

## 작업 분류

성능 측정이므로 Experiment 프로파일로 기록한다. worksheet 4번 표에 장비, 빌드 옵션, 입력, 반복 횟수, 결과를 모두 적는다. 정답 값은 없다.

---

## 4-A · 접근 순서만 다르다

배열의 모든 원소를 **정확히 한 번씩** 읽어 더한다. 다른 것은 순서뿐이다.

```text
sequential : data[0], data[1], data[2], data[3], ...      인접한 주소를 차례로
shuffled   : data[52817], data[3], data[901244], ...      무작위로 섞은 순서
```

두 방식 모두 같은 함수(`sum_in_order`)가 `order[]` 배열을 따라 읽는다. **실행하는 명령은 같고 접근하는 주소만 다르다.** 두 순서의 합계(checksum)가 같아야 측정이 올바르다.

### 예측

배열 크기 16 KiB, 256 KiB, 4 MiB, 64 MiB 각각에서 `shuffled / sequential` 비율을 예측한다. 크기가 커지면 비율이 어떻게 변할까?

### 실행

```bash
make
./access_pattern                  # 기본: 16, 256, 4096, 65536 KiB
./access_pattern 64 512 2048 8192 # 원하는 크기(KiB)를 직접 지정 (최대 16개, 1~262144)
```

64 MiB 측정은 배열 두 개(128 MiB)를 쓴다. 메모리가 1 GB인 장비에서는 다른 프로그램을 닫고 실행한다.

출력 열의 의미:

| 열 | 의미 |
| --- | --- |
| `sequential_ns`, `shuffled_ns` | 원소 하나를 읽는 데 걸린 평균 시간(ns), 5회 측정의 median |
| `ratio` | shuffled ÷ sequential |
| `checksum` | 두 순서의 합계가 같으면 `일치` |

### 해석

1. 작은 배열에서는 두 순서의 차이가 거의 없는가? 왜 그럴까?
2. 비율이 갑자기 커지는 크기 구간은 어디인가? Lab 3(1차시)의 `lscpu`에서 확인한 L1d, L2 캐시 크기와 비교한다.
3. 64 MiB에서도 sequential은 빠르다면, CPU가 다음에 읽을 주소를 **미리 가져왔을** 가능성이 있다(하드웨어 프리페치). shuffled 순서는 왜 미리 가져올 수 없을까?
4. 본문 11절의 **캐시 라인**과 **공간 지역성**으로 결과를 설명한다. → 다음 차시 "캐시는 왜 존재하는가"에서 이어서 측정한다.

---

## 4-B · 복사할 때마다 프레임 하나가 더 생긴다

카메라 프레임 하나(기본 480×640×3, 1바이트/채널)를 `bytearray`로 흉내 내고 세 가지를 잰다.

```bash
python3 image_buffer_cost.py
python3 image_buffer_cost.py --height 1080 --width 1920    # Full HD
python3 image_buffer_cost.py --pipeline-stages 8
```

| 출력 블록 | 확인할 것 |
| --- | --- |
| [1] 프레임 크기 | 순수 픽셀 데이터가 본문 10절 계산(921,600바이트)과 같은가? 객체 크기는 얼마나 더 큰가? |
| [2] 복사 vs 뷰 | `bytes(frame)`, `frame[:half]`는 새 메모리를 얼마나 할당하는가? `memoryview`는? 시간은? |
| [3] 파이프라인 보관 | 단계마다 복사해 모두 보관하면 프레임 몇 개 분량이 필요한가? 원본을 공유하면? |

"새 할당 최대치"는 Python의 `tracemalloc`이 추적한 값이다. 프로세스 전체 메모리(RSS)와는 다르다.

### 해석

1. Python 슬라이스 `frame[:half]`는 복사인가 뷰인가? 측정값을 근거로 답한다.
2. 30 fps 카메라에서 프레임마다 복사를 4번 하면, 1초 동안 복사하는 데이터는 몇 MiB인가? Full HD라면?
3. `memoryview`처럼 복사하지 않고 공유하면 **어떤 위험**이 생기는가? (힌트: 테스트 `test_memoryview_shares_original_buffer` — 원본을 바꾸면 뷰도 바뀐다)
4. 본문 12절의 세 질문(불필요한 복사, 큰 버퍼의 보관, 처리 순서)에 이 Lab의 결과로 답한다.

## 검증

차시 폴더(`02-memory-is-cost`)에서:

```bash
python3 -m unittest discover -s lab4-access-and-copy-cost -v
```

테스트는 프레임 크기 계산, 잘못된 입력 거부, 슬라이스(복사)와 memoryview(공유)의 의미, 복사/공유 파이프라인의 메모리 차이를 검증한다.
