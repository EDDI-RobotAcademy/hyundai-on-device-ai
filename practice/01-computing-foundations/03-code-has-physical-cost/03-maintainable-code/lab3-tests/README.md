# Lab 3 — 테스트: 약속을 코드로 남기고, 그 테스트가 실수를 잡는지 재기

**본문 15~23절 · Python · 1시수**

## 1단계: assert와 unittest (본문 17~19절)

```bash
python3 examples/01_assert.py
python3 -O examples/01_assert.py
python3 examples/02_first_unittest.py -v
```

`-O`로 실행하면 두 번째 `assert` 다음 줄까지 출력된다. `assert`가 꺼졌기 때문이다. 그래서 사용자 입력과 장치 값의 검증에는 `assert`가 아니라 `if`와 `raise`를 쓴다 (본문 17절, Lab 2의 `parse_temperature`).

## 2단계: 본문의 테스트로 시작하기 (본문 21절)

```bash
cp lecture_tests.py ../lab1-modules/temperature_project/test_rules.py
cd ../lab1-modules/temperature_project
python3 -m unittest -v
cd -
```

본문 21절의 테스트 7개다. Lab 1, 2를 마쳤다면 모두 통과한다.

## 3단계: 이 테스트는 어떤 실수를 잡는가 (본문 16, 22절)

```bash
python3 measure_test_strength.py
```

이 도구는 내 테스트를 세 번 실행한다.

1. **내 `rules.py`로:** 지금 내 코드가 약속을 지키는가 (회귀 테스트)
2. **기준 `rules.py`로:** 본문 20절 코드다. 여기서 실패하면 내 테스트의 **기대값**이 틀린 것이다
3. **일부러 실수를 하나씩 넣은 `rules.py` 10개로:** 테스트가 실패하면 그 실수를 "잡음", 통과하면 "살아남음"

실행 전에 예측한다: 본문의 테스트 7개는 10개 실수 중 몇 개를 잡을까?

## 4단계: 살아남은 실수를 잡는 테스트 추가하기

`test_rules.py`에 테스트를 더해, 살아남은 실수가 없을 때까지 반복한다. 도구는 "추가할 테스트"의 힌트를 준다.

| 쓸 기능 | 예 |
| --- | --- |
| 값 비교 | `self.assertEqual(parse_temperature("-40"), -40.0)` |
| 예외 종류 | `with self.assertRaises(ValueError): parse_temperature(None)` |
| 예외의 이유 | `with self.assertRaisesRegex(ValueError, "유효한 유한 숫자"): parse_temperature("nan")` |
| 파일이 필요한 함수 (심화) | `tempfile.TemporaryDirectory()`로 임시 폴더를 만들고 그 안에 파일을 쓴다 |

테스트 메서드 이름은 `test_`로 시작하고, 이름만 읽어도 **조건과 기대**가 보이게 짓는다 (예: `test_range_ends_are_accepted`).

## 해석 질문

1. 본문의 테스트 7개가 놓친 실수들의 공통점은? (힌트: 경계, 다른 종류의 잘못된 입력, 이유)
2. 테스트의 기대값을 일부러 틀리게 바꿔 보고(예: 50.0 → "정상") 2번 결과를 본다. 테스트가 틀리면 어떤 일이 생기는가?
3. 10개를 모두 잡았다. 그러면 이 프로그램은 실제 Raspberry Pi 센서와 함께 써도 안전한가? 본문 23절 표로 답한다.

## Windows PC에서

`python3` 대신 `python`, `cp` 대신 `Copy-Item lecture_tests.py ../lab1-modules/temperature_project/test_rules.py`, `cd -` 대신 `cd ../../lab3-tests`. 이 PC(Python 3.12)에서 본문 테스트 7개는 10개 중 5개를 잡았다(경계 2개, 0.0으로 바꾸기, 글자 그대로 돌려주기, 범위 검사 빠짐). 테스트 4개를 더하면 10개를 모두 잡았다.

## 검증

```bash
python3 -m unittest discover -s . -v
```

- 실수 10개가 모두 기준 코드를 실제로 바꾸고, 바꾼 코드도 문법이 맞음
- 본문 테스트 7개: 기준에서 통과, 정확히 위의 5개를 잡고 5개가 살아남음
- 테스트 4개를 더하면 모두 잡음(종료 코드 0), 기대값이 틀린 테스트는 기준에서 실패로 보고
- 내 `rules.py`의 회귀(위험 경계 실수)를 내 테스트가 잡음, 불러올 수 없는 테스트 파일·없는 파일·폴더 밖 경로는 알림
- `assert`가 `-O`에서 꺼짐, `02_first_unittest.py`의 테스트 3개 통과
