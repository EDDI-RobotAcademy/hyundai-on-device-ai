# 본문 19절: 예시 온도 목록에서 30도 이상을 세고 출력한다 (실제 센서가 아니다)
readings = [27, 31, 35, 29]
warning_count = 0

for temperature in readings:
    if temperature >= 30:
        warning_count += 1
        print("고온 감지:", temperature)

print("경고 횟수:", warning_count)
