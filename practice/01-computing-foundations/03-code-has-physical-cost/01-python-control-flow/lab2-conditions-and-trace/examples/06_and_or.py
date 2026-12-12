# 본문 12절: 두 조건이 모두 참일 때만 경고한다. sensor_ok를 False로 바꿔서도 따라가 본다
temperature = 32
sensor_ok = True

if temperature >= 30 and sensor_ok:
    print("고온 경고")
