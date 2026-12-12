# Lab 2 · 주파수 응답: 무엇이 얼마나 남는가

**본문 09~12, 19, 23, 24절 · 1시수**

"빠른 변화"를 주파수로 나타내면 RC 필터가 주파수마다 진폭을 얼마나 남기는지 한 곡선으로 볼 수 있다. 차단 주파수 fc = 1/(2πRC)는 진폭이 70.7%(-3dB)가 되는 지점이다. 그 위에서 갑자기 0이 되지는 않는다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `frequency_lab.py` | `calc`: fc와 주파수별 진폭 비율·지연. `draw`: 그림 4개 |
| `frequency_exercises.py` | **연습 문제** (학습자가 작성): fc, 저역·고역 진폭 비율, 데시벨 |
| `check_frequency_exercises.py` | 연습 문제 점검기 |
| `test_frequency_lab.py` | 도구 테스트 |

## 1. 계산 (`calc`)

```bash
python3 frequency_lab.py calc --ohms 3300 --microfarads 10 --hertz 0 0.5 4.82 50 --noise-volts 0.2
```

출력 예 (본문 10, 19절):

```text
RC = 3300 Ω × 10 µF = 33 ms
fc = 1 / (2π × RC) = 4.823 Hz
주파수 | 저역통과 진폭 | 고역통과 진폭 | 저역통과 지연
  0 Hz | 100.0% (0.0 dB) | 0.0% (-inf dB) | - | 0.2 V → 0.2 V
  0.5 Hz | 99.5% (-0.0 dB) | 10.3% (-19.7 dB) | 32.88 ms | 0.2 V → 0.1989 V
  4.82 Hz | 70.7% (-3.0 dB) | 70.7% (-3.0 dB) | 25.92 ms | 0.2 V → 0.1415 V
  50 Hz | 9.6% (-20.4 dB) | 99.5% (-0.0 dB) | 4.694 ms | 0.2 V → 0.0192 V
```

마지막 열은 0.2V 정현파가 저역통과 뒤에 남는 진폭이다 (본문 10절: 50Hz 0.2V → 약 0.019V).

## 2. 그림 (`draw`)

```bash
python3 frequency_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `bode-lowpass` | 09, 10, 23 | 로그-로그 곡선. fc 위에서는 주파수 10배마다 진폭이 약 1/10. 절벽이 아니다 |
| `three-sines` | 10, 11 | 1V 정현파 세 개가 필터 뒤 99.5% / 70.7% / 9.6%로. 느린 신호도 약 33ms 늦다 |
| `lowpass-vs-highpass` | 12 | 같은 R·C, 출력 위치만 다르다. fc에서 둘 다 70.7%. 고역통과는 0Hz(직류)를 0%로 |
| `resistor-moves-cutoff` | 08, 24 | C 10µF 고정, R 1k / 3.3k / 10kΩ → fc 15.9 / 4.82 / 1.59Hz. 50Hz는 30.3 / 9.6 / 3.2% 남고, 95% 응답은 30 / 99 / 300ms |

## 3. 연습 문제

```bash
python3 check_frequency_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `cutoff_frequency_hertz` | 7 | 2π를 빠뜨리면 6.28배 틀린다 |
| `lowpass_amplitude_ratio` | 8 | 제곱근을 빠뜨리거나 fc에서 0으로 자르면 틀린다 |
| `highpass_amplitude_ratio` | 6 | 1 - 저역통과가 아니다 (fc에서 둘 다 70.7%) |
| `amplitude_ratio_decibels` | 7 | 진폭은 20 × log10. 0과 음수는 거절 |

## 생각해 볼 것

- "저역통과는 낮은 전압만 통과시킨다"는 왜 틀렸는가? `three-sines`에서 진폭이 1V인 세 입력을 근거로 답한다.
- 본문 24절 보기 ②를 `resistor-moves-cutoff`의 숫자로 반박한다.
