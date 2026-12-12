# 심화 (일부러 틀린 예제): 함수 안에서 전역 이름에 += 를 하면
# 그 이름은 **이 함수의 지역 이름**이 된다. 지역 이름에는 아직 값이 없으므로 읽을 수 없다.
alert_count = 0


def record_alert():
    alert_count += 1


print("시작:", alert_count)
record_alert()
print("끝:", alert_count)
