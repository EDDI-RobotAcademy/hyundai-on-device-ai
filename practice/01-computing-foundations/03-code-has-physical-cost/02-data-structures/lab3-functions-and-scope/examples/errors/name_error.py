# 본문 22절 NameError (일부러 틀린 예제): 함수 안에서 만든 이름은 함수가 끝나면 바깥에서 쓸 수 없다
def count_cars(labels):
    car_count = 0
    for label in labels:
        if label == "car":
            car_count += 1
    return car_count


count_cars(["car", "person", "car"])
print("차량 수:", car_count)
