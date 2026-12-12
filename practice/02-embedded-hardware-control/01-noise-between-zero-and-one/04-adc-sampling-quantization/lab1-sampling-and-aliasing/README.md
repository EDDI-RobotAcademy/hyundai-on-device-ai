# Lab 1 · 샘플링과 에일리어싱: 언제, 얼마나 자주 읽는가

**본문 01~08, 23절 · 1시수**

ADC는 연속된 전압을 정해진 순간에만 읽는다. 읽는 간격이 변화보다 길면 빠른 변화가 느린 가짜 변화로 보이고(에일리어싱), 샘플만으로는 둘을 구별할 수 없다. 그래서 너무 빠른 성분은 ADC **앞**에서 줄인다.

## 파일

| 파일 | 역할 |
| --- | --- |
| `adc_model.py` | 이상적 ADC 식 모음 (Lab 1~4 도구가 함께 쓴다): 코드, LSB, 구간 가운데 전압, SAR, 보이는 주파수 |
| `sampling_lab.py` | `rate`: 샘플 간격과 나이퀴스트 판정. `compare`: 본문 23절 표. `draw`: 그림 4개 |
| `sampling_exercises.py` | **연습 문제** (학습자가 작성): 샘플 간격, 코사인 샘플 값, 나이퀴스트 판정 |
| `check_sampling_exercises.py` | 연습 문제 점검기 |
| `test_sampling_lab.py` | 도구 테스트 |

## 1. 계산 (`rate`, `compare`)

```bash
python3 sampling_lab.py rate --sample-hertz 10 --signal-hertz 8
python3 sampling_lab.py compare --low-hertz 2 --high-hertz 8 --sample-hertz 10
```

출력 (본문 23절과 같다):

```text
t=0.0s  2Hz=+1.000  8Hz=+1.000
t=0.1s  2Hz=+0.309  8Hz=+0.309
t=0.2s  2Hz=-0.809  8Hz=-0.809
t=0.3s  2Hz=-0.809  8Hz=-0.809
t=0.4s  2Hz=+0.309  8Hz=+0.309
t=0.5s  2Hz=+1.000  8Hz=+1.000
샘플 점에서 두 값의 가장 큰 차이 = 9.44e-16 → 같다 (구별할 수 없다)
8 Hz는 10 Hz 샘플링에서 2 Hz로 보인다
```

`--high-hertz 3`으로 바꿔 보면 차이가 생긴다. 어떤 주파수 쌍이 같은 샘플을 남기는지 `rate --signal-hertz`로 찾아본다.

## 2. 그림 (`draw`)

```bash
python3 sampling_lab.py draw all
```

| 그림 | 본문 | 볼 것 |
| --- | --- | --- |
| `three-views` | 01, 03 | 같은 신호의 곡선(원래), 빨간 점(언제 읽었나, 10Hz), 초록 계단(3비트로 얼마나 세밀하게) |
| `sampling-rates` | 04 | 2Hz를 5·20·100Hz로 읽으면 주기당 2.5·10·50개. 촘촘할수록 모양은 남지만 숫자도 많아진다 |
| `aliasing-2-8hz` | 06, 23 | 10Hz 샘플 점 11개에서 2Hz와 8Hz의 값이 같다 |
| `folding-and-filter` | 07, 08 | 100Hz 샘플링에서 60·140Hz는 40Hz로, 90Hz는 10Hz 신호 자리로 접힌다. ADC 앞 RC(fc 48Hz)는 이를 0.63·0.33·0.47로 줄이지만 없애지는 못한다 |

`folding-and-filter`의 RC(3.3kΩ·1µF)와 잡음 주파수는 설명용 선택이다. RC 식은 3차시 Lab 1의 `rc_model.py`를 쓴다.

## 3. 연습 문제

```bash
python3 check_sampling_exercises.py
```

| 함수 | 사례 수 | 핵심 |
| --- | --- | --- |
| `sample_period_seconds` | 8 | 1 / fₛ |
| `cosine_samples` | 12 | t = n / fₛ에서 cos(2πft). count는 int (bool은 안 된다) |
| `satisfies_nyquist` | 9 | fₛ > 2f_max. **정확히 두 배는 부족** |

다 작성했으면 `cosine_samples(2, 10, 6)`과 `cosine_samples(8, 10, 6)`을 출력해 본문 23절 표와 비교한다.

## 생각해 볼 것

- `folding-and-filter`에서 90Hz 잡음이 10Hz 신호와 같은 자리에 겹쳤다. 샘플링 뒤에 이동평균을 하면 이 잡음만 골라 지울 수 있을까?
- 관심 신호가 40Hz까지인데 fₛ = 81Hz로 정하면 나이퀴스트는 충족한다. 그래도 실제 장비에서 더 높은 속도를 고르는 이유는? (본문 07절)
