# Lab 1 — 같은 20인데 결과가 다르다

**본문 01, 04~09절 · Python · 1시수**

이 Lab은 **먼저 예측하고, 그다음 실행한다.** 예측이 틀린 칸이 가장 많이 배우는 칸이다.

## 1단계: 대화형 Python으로 시작 (본문 01, 04절)

```bash
python3
```

`>>>`가 보이면 한 줄씩 입력한다. 끝낼 때는 `exit()`.

```python
>>> print("안녕하세요")
>>> age = 20
>>> age
>>> age = 21
>>> age
>>> type(age)
```

변수 `age`는 값을 담는 상자가 아니라 값에 붙인 이름표다. `age = 21`은 이름표를 다른 값으로 옮긴 것이다.

## 2단계: 예측표 (본문 05, 06, 08, 09절)

```bash
python3 value_lab.py predict
```

식 31개가 번호와 함께 나온다(5구역은 4단계 심화에서 확인한다). worksheet 1번 표에 **결과와 자료형**을 적는다. 오류가 날 것 같으면 오류 이름(`TypeError`, `ValueError`)을 적는다. 다 적은 뒤에 구역별로 확인한다.

```bash
python3 value_lab.py reveal --section 1
python3 value_lab.py reveal --section 2
python3 value_lab.py reveal --section 3
python3 value_lab.py reveal --section 4
```

특히 이 칸들을 비교한다.

| 비교 | 왜 다른가 |
| --- | --- |
| `20 + 3`과 `"20" + "3"` | |
| `7 / 2`와 `7 // 2`와 `7 % 2` | |
| `6 / 2`의 자료형 | |
| `30 >= 30`과 `30 > 30` | |
| `int("20")`과 `int("20.5")` | |

## 3단계: input()이 돌려주는 것 (본문 07절)

`input()`은 키보드로 친 글자를 **언제나 str로** 돌려준다. 사용자가 무엇을 칠지 모르니, 여러 글자를 넣어 본다.

```bash
python3 value_lab.py convert 20
python3 value_lab.py convert " 20 "
python3 value_lab.py convert 20.5
python3 value_lab.py convert 스무살
python3 value_lab.py convert ""
```

| 사용자가 친 글자 | `int()` | `float()` | `+ "1"` |
| --- | --- | --- | --- |
| `20` | | | |
| `20.5` | | | |
| `스무살` | | | |

`int(29.9)`가 29인 것(반올림이 아니라 버림)도 함께 적는다. 온도 29.9를 정수로 바꾸고 30과 비교하면 무엇이 달라지는가?

## 4단계 (심화): 실수는 정확하지 않을 수 있고, 값마다 크기가 있다

```bash
python3 value_lab.py reveal --section 5
python3 value_lab.py sizes
```

- `0.1 + 0.2`는 `0.30000000000000004`다. 컴퓨터는 실수를 2진수 64비트로 저장하므로 0.1을 정확히 표현할 수 없다. 센서값처럼 계산을 거친 실수를 `==`로 비교하면 생각과 다를 수 있다. 경계 비교는 `>=`처럼 범위로 쓰는 것이 안전하다.
- `sizes`는 값 하나가 메모리에서 차지하는 바이트다. 정수 20 하나도 수십 바이트다(자료형 정보와 참조 개수를 함께 저장한다). 모듈 1 · 2차시 Lab 1에서 C의 `uint32_t` 값 300이 딱 4바이트였던 것과 비교한다. **코드는 추상적이지만, 값은 메모리를 쓴다.**

## 해석 질문

1. 온도 센서 프로그램이 `input()`으로 `30`을 받아 `if temperature >= 30:`으로 비교했더니 `TypeError`가 났다. 오류 메시지 없이 설명하고, 한 줄로 고친다.
2. `print("나이: " + 20)`을 고치는 방법 두 가지를 적는다(본문 20절의 `str()`과 `print`의 쉼표).
3. 평균 온도를 `total / count`로 구했더니 `25.0`이 나왔다. `25`가 아니라 `25.0`인 이유는?

## Windows PC에서

`python3` 대신 `python`. 모든 결과가 같다(계산은 OS와 무관하다). `sizes`의 바이트 수는 Python 3.12, 64비트 Windows에서 `0`과 `20`이 28, `20.5`가 24, `"20"`이 43, `"온도"`가 62, `None`이 16이었다. Raspberry Pi OS 64비트의 같은 Python 버전에서는 같을 것으로 예상하지만 직접 확인해 적는다.

## 검증

```bash
python3 -m unittest discover -s . -v
```

- 본문의 실행 결과와 일치: 자료형 5종, `"20" + "3"` = `'203'`, 연산자 7종(`-7 // 2` = -4 포함), 비교와 `and`·`or`·`not`
- 오류는 프로그램을 멈추지 않고 오류 이름으로 보여 줌(`TypeError`, `ValueError`)
- `input()` 글자 변환 규칙(앞뒤 공백 허용, `"20.5"`는 `int()` 불가), 길이 제한
- `predict`는 결과를 보여 주지 않음, 없는 구역 번호 거부
