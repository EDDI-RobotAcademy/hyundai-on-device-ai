# Lab 2 — pandas 표: 읽기, 고르기, 정제, 묶기

**본문 12~19, 21절 · Python + pandas · 1시수**

## 1단계: 표 예측하기

```bash
python3 table_lab.py predict --section 2
python3 table_lab.py reveal --section 2
```

Lab 1과 같은 방식이다. 구역마다 예측을 worksheet 2번에 적은 뒤 확인한다.

| 구역 | 내용 | 꼭 볼 것 |
| --- | --- | --- |
| 1 | DataFrame과 Series | 열 하나는 Series, 열 목록은 DataFrame |
| 2 | CSV 읽기 | 2-2 `오류`가 섞인 열은 숫자 열이 아니다, 2-4 `오류`는 결측으로 세지 않는다 |
| 3 | `loc`와 `iloc` | 걸러 낸 표에서 `loc[1]`(이름이 1인 행)과 `iloc[1]`(두 번째 행)은 다르다 |
| 4 | 결측값 | 4-4 0으로 채운 평균, 4-5 `count()`와 `len()`, 4-6 결측은 50 이상이 아니다 |
| 5 | 평균과 중앙값 | 5-2 가장 큰 값을 빼면 무엇이 바뀌는가 |
| 6 | `groupby` | 6-3 `size()`와 `count()`, 6-4 전체 평균과 센서 평균의 평균 |
| 7 | 이동평균 | 앞의 두 값이 `nan`인 이유, 튄 값 42가 30으로 낮아짐 |

## 2단계: 연습 문제

`sensor_log.csv`는 본문 21절의 가상 기록이다. 온도 열 `raw_temp`를 **글자 그대로** 읽는다.

```python
import pandas as pd
log = pd.read_csv("sensor_log.csv", dtype=str)
```

`table_exercises.py`의 함수 4개를 작성한다.

| 함수 | 할 일 | 점검기가 잡는 흔한 실수 |
| --- | --- | --- |
| `parse_temperatures` | 글자 → 숫자, 실패는 NaN | 0으로 채움, `errors="coerce"` 없이 오류 |
| `unparsed_records` | 무언가 적혀 있지만 숫자가 아닌 행 | 빈 칸까지 넣음, 인덱스를 0부터 다시 매김 |
| `sensor_summary` | 센서별 rows, count, mean, median | count 대신 행 수, 반올림 없음, 0으로 채운 뒤 평균, 열 순서 |
| `rows_to_check` | limit 이상인 행 (확인 대상) | `>`로 경계값을 뺌, `temp_c` 대신 `raw_temp`, **받은 표에 열 추가** |

```bash
python3 check_tables.py
```

점검기는 표의 값과 자료형, **인덱스**, 열 이름을 비교한다. 인덱스는 원래 기록의 몇 번째 행이었는지를 알려 준다. 걸러 낸 결과에서 인덱스를 지우면 원본 기록으로 돌아갈 수 없다.

`rows_to_check` 안에서 `log["temp_c"] = ...`로 받은 표에 열을 더하면 "인자 다름"이 나온다. 함수를 부른 쪽의 표까지 바뀌기 때문이다. `log.assign(temp_c=...)`은 새 표를 만든다.

## 해석 질문

1. `sensor_summary`의 B는 mean 38.67, median 27.25다. 이 차이를 만든 행을 `rows_to_check`로 찾을 수 있는가? 그 행을 빼고 평균을 내도 되는가? (본문 16, 21절)
2. A는 rows 4, count 3이다. 이 1개의 차이를 보고서에 어떻게 적어야 다음 사람이 원인을 찾을 수 있는가? `unparsed_records`의 결과를 근거로 쓴다.
3. 센서 A와 B를 섞은 평균은 몇이고, 그 숫자는 어느 위치의 온도인가? (6구역)

## Windows PC에서

`python3` 대신 `python`. 이 PC(Python 3.12, pandas 3.1.2)에서 `reveal`의 결과를 확인했다.

- pandas 3부터 글자 열의 dtype은 `str`(`StringDtype`)이다. pandas 2 이하는 `object`로 보인다. 2-3(`mean`)의 오류 메시지도 버전마다 다르다.
- 2-1에서 CSV의 `27.0`은 숫자가 아니라 글자 `'27.0'`으로 남았다. 같은 열에 `오류`가 있기 때문이다 (2-5와 비교).

## 검증

```bash
python3 -m unittest discover -s . -v
```

- 32개 코드가 모두 실행되거나 예상한 오류를 냄. 본문의 결과(13~19절)와 같음
- `loc`/`iloc`의 차이, `오류`는 결측이 아님, 결측은 50 이상이 아님, `size`/`count`의 차이를 확인
- 표 비교: 인덱스·열 이름·dtype이 다르면 다름, NaN끼리는 같음
- **점검기:** 맞는 구현은 모두 통과, 시작 파일은 "아직", 위 표의 실수를 모두 잡음 (받은 표에 열을 더하면 "인자 다름")
