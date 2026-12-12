# 본문 09, 12, 20절: Traceback 읽기 (일부러 끝까지 잡지 않는 예제)
# python3 traceback_chain.py 로 실행하고, 맨 아래 줄부터 위로 읽는다.
def parse_temperature(raw):
    try:
        return float(raw)
    except ValueError as error:
        raise ValueError(f"온도 값은 숫자여야 합니다: {raw!r}") from error


def average_temperature(readings):
    total = 0.0
    for raw in readings:
        total += parse_temperature(raw)
    return total / len(readings)


print("평균 계산 시작")
print(average_temperature(["23.5", "52", "오류"]))
print("평균 계산 끝")
