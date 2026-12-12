# 본문 23절 개념 확인: 실행하기 전에 출력을 먼저 예측한다
def add_item(items):
    items.append("car")
    return len(items)


data = ["person"]
result = add_item(data)
print(result, data)
