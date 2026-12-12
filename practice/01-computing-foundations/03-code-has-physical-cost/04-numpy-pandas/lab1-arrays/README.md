# Lab 1 — NumPy 배열: 모양, 방향, 자료형

**본문 02~11절 · Python + NumPy · 1시수**

## 1단계: 배열 예측하기

```bash
python3 array_lab.py predict --section 1
python3 array_lab.py reveal --section 1
```

구역마다 `predict`로 코드를 보고 `?` 줄의 값을 worksheet 1번에 먼저 적은 뒤 `reveal`로 확인한다. 배열이면 **모양(shape)** 도 함께 적는다. `reveal`은 배열의 shape와 dtype을 함께 보여 준다.

| 구역 | 내용 | 꼭 볼 것 |
| --- | --- | --- |
| 1 | `ndim`, `shape`, `size`, `dtype` | 1-7 행마다 길이가 다르면, 1-8 글자가 하나라도 섞이면 |
| 2 | 인덱스와 슬라이스 | 2-7 슬라이스를 고치면 원본도 바뀐다 (모듈 3 · 2차시의 "이름과 객체") |
| 3 | list와 배열의 연산 | 3-5 `"24.1" + "25.3"`, 3-6 글자 배열에 숫자 더하기 |
| 4 | 요약과 `axis` | 4-6 `nan`이 하나 있으면 평균도 `nan`이다 |
| 5 | Boolean Mask | 5-5 `and` 대신 `&`, 5-6 `nan >= 30`은 `False` |
| 6 | 브로드캐스팅 | 6-4 정사각형 배열은 방향이 틀려도 **오류 없이** 계산된다 |
| 7 | `dtype` | 7-4 `uint8`에서 200 + 200, 7-6 정수 배열에 2.7 넣기 |

`axis`는 "어느 축을 줄여 없앨 것인가"로 읽는다. `(2, 3)` 배열에서 `axis=0`을 줄이면 결과 모양은 `(3,)`, `axis=1`을 줄이면 `(2,)`다.

## 2단계: 연습 문제

`array_exercises.py`의 함수 6개를 반복문 없이 배열 연산으로 작성한다.

| 함수 | 쓰는 것 | 점검기가 잡는 흔한 실수 |
| --- | --- | --- |
| `frame_bytes` | `np.dtype(...).itemsize` | `np.prod` 결과(`np.int64`)를 그대로 돌려줌 |
| `sensor_means` | `mean(axis=...)` | 방향이 반대, 전체 평균 |
| `readings_at_or_above` | Boolean Mask | `>`로 경계값 30을 뺌 |
| `count_at_or_above` | Mask + `sum(axis=...)` | 전체 개수 하나만 돌려줌 |
| `apply_offsets` | 브로드캐스팅 (`[:, np.newaxis]`) | `readings + offsets`: 2×3은 오류, **3×3은 틀린 값**. 받은 배열을 `+=`로 바꿈 |
| `normalize_pixels` | `astype(np.float32)` | `image / 255`는 float64 |

```bash
python3 check_arrays.py
```

점검기는 값뿐 아니라 **모양과 dtype**도 비교한다. 실수 값은 계산 순서에 따른 마지막 자리 차이를 허용한다. 반복문으로 써도 모양과 dtype이 같으면 통과한다. 다만 Lab 4에서 그 비용을 잰다.

## 해석 질문

1. 센서 4개가 100번씩 잰 값을 `(4, 100)`으로 두었다. 센서별 평균과 시각별 평균은 각각 어떤 `axis`이고, 결과 모양은 무엇인가? 데이터를 `(100, 4)`로 두었다면 어떻게 바뀌는가?
2. `apply_offsets`를 `readings + offsets`로 쓰면 3×3 사례에서만 오류 없이 틀린다. 실제 센서 수와 측정 횟수가 우연히 같을 때 이 버그를 어떻게 막겠는가?
3. 카메라 영상(`uint8`)의 밝기를 1.5배 하려고 `frame * 2`를 하면 무엇이 문제인가? (7구역)

## Windows PC에서

`python3` 대신 `python`. 이 PC(Python 3.12, NumPy 2.5.5)에서 `reveal`의 결과를 확인했다.

- 정수 배열의 기본 dtype은 `int64`다. NumPy 1.x의 Windows는 `int32`여서 7-2의 바이트 수가 12로 나온다. Raspberry Pi OS·Jetson(64비트 Linux)은 `int64`다.
- 배열에서 꺼낸 값 하나는 `np.int64(10)`처럼 보인다. NumPy 2부터 이렇게 표시한다.
- `np.float32(0.1) == 0.1`은 NumPy 2에서 `True`라서 넣지 않았다(1.x에서는 `False`). 7-7처럼 `float(...)`로 바꿔 차이를 본다.

## 검증

```bash
python3 -m unittest discover -s . -v
```

- 48개 코드가 모두 실행되거나 예상한 오류를 냄. 본문의 결과(04~11절)와 같음
- 슬라이스의 원본 공유, 글자가 섞인 배열, `nan` 평균, uint8 넘침, 정사각형 브로드캐스팅을 확인
- 화면에 보이는 코드가 실제로 실행하는 함수 본문과 같음, `predict`는 결과를 보여 주지 않음
- 배열 비교: dtype·shape가 다르면 다름, `nan`끼리는 같음, 마지막 자리 차이는 허용
- **점검기:** 맞는 구현은 모두 통과, 시작 파일은 "아직", 위 표의 실수를 모두 잡음 (방향이 틀린 보정은 2×3에서 오류, 3×3에서 다름, `+=`는 "인자 다름")
