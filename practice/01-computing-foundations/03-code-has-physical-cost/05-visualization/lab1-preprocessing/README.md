# Lab 1 — 그리기 전에 정리한다: 원본 보존, 결측, 보간, 시간 점검

**본문 05~09, 13, 14, 17, 19, 20절 · Python + pandas · 1시수**

## 1단계: 전처리 결과 예측하기

```bash
python3 preprocess_lab.py predict --section 3
python3 preprocess_lab.py reveal --section 3
```

모듈 3 · 4차시와 같은 방식이다. `?` 줄의 값(또는 오류 이름)을 worksheet 1번에 먼저 적고 확인한다. 7개 구역, 30개 코드.

| 구역 | 내용 | 꼭 볼 것 |
| --- | --- | --- |
| 1 | 원본과 계산용 열 | 1-4 `오류`는 `isna()`로 세지 않는다. 1-5 변환한 뒤에도 원본 글자가 같은 행에 남는다 |
| 2 | 결측은 0이 아니다 | 2-2 0으로 채우면 최솟값이 0이 된다 (그래프의 급락) |
| 3 | 보간 | 3-2 `limit=1`은 긴 구간의 **앞부분만** 채운다, 3-3 끝의 결측은 앞의 값으로 채워진다, 3-5/3-6 위치 기준과 시간 기준 보간 |
| 4 | 시간 점검 | 4-2 간격 0분(중복)과 -1분(거꾸로) |
| 5 | 평균과 중앙값 | 5-2 본문 14절의 25.28과 24.0, 5-4 NumPy의 `max`는 NaN 하나로 NaN이 된다 |
| 6 | 이동평균 | 6-3 38.7이 28.9로 줄고, 6-4 가장 높은 곳이 뒤로 밀리며 넓어진다, 6-5 가운데 맞춤은 급등 **전**부터 오른다 |
| 7 | 히스토그램 구간 | 7-1/7-3 같은 8개 값이 구간에 따라 [2, 2, 2, 2]도, [1, 4, 3]도 된다. 7-4 `np.histogram`은 NaN을 받지 않는다 |

## 2단계: 연습 문제

`preprocess_exercises.py`의 함수 4개를 작성한다.

| 함수 | 할 일 | 점검기가 잡는 흔한 실수 |
| --- | --- | --- |
| `fill_short_gaps` | 연속 결측이 `max_gap`개 이하인 안쪽 구간만 보간 | `interpolate(limit=...)`로 긴 구간의 앞부분을 채움, 끝을 채움, 인덱스를 다시 매김, `max_gap < 1`을 받아들임, **받은 Series를 `inplace`로 바꿈** |
| `preprocessing_record` | 원본 열 + `temp_C`, `temp_plot`, `is_interpolated`, `needs_review` | 0으로 채움, `>=`, 보간한 값을 점검 대상으로 봄, 결측을 모두 "보간함"으로 표시, **받은 표에 열 추가** |
| `summary_numbers` | rows, count, mean, median, min, max | `np.float64`로 돌려줌, count 대신 행 수, 0으로 채운 평균 |
| `timing_problems` | 중복·거꾸로·간격이 긴 행의 레이블 | 레이블 대신 위치, 정확히 1분을 간격 문제로 봄, 중복의 첫 행까지 넣음 |

```bash
python3 check_preprocessing.py
```

`preprocessing_record`의 결과는 본문 19절의 표와 같은 생각이다. **무슨 숫자가 있었나**(`temp_raw`)와 **그 숫자를 어떻게 다뤘나**(`temp_C`, `temp_plot`, `is_interpolated`)를 한 행에 함께 둔다. Lab 2의 선 그래프는 이 표를 받아 그린다.

## 해석 질문

1. 본문 20절은 `interpolate(limit=1, limit_area="inside")`를 썼다. 결측이 두 칸 이어진 기록에 이 코드를 쓰면 어떻게 되는가 (3-2)? `fill_short_gaps`와 무엇이 다른가?
2. `needs_review`를 `temp_plot`이 아니라 `temp_C`로 판단한 이유는? 보간한 값이 30을 넘는 경우를 만들어 설명한다.
3. 6-5처럼 가운데 맞춤 이동평균을 실시간 경보에 쓰면 무엇이 문제인가?

## Windows PC에서

`python3` 대신 `python`. 이 PC(Python 3.12.16, pandas 3.1.2, NumPy 2.5.5)에서 `reveal`의 결과를 확인했다. 본문 05~09, 14, 17, 20절의 출력과 같았다.

- 3-1은 본문처럼 `23.700000000000003`이 나오지만, 이 실습은 `round(2)`로 보여 준다.
- 날짜 열의 dtype은 이 PC에서 `datetime64[us]`였다. pandas 버전에 따라 `datetime64[ns]`로 보일 수 있다 (다른 버전에서는 실행하지 않았다).

## 검증

```bash
python3 -m unittest discover -s . -v
```

- 30개 코드가 모두 실행되거나 예상한 오류를 냄. 본문 07~09, 13, 14, 17절의 결과와 같음
- **점검기:** 맞는 구현은 모두 통과, 시작 파일은 "아직", 위 표의 실수를 모두 잡음 (받은 값을 바꾸면 "인자 다름")
