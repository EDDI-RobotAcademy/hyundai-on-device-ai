# 본문 16절 심화: 기본값으로 리스트를 그대로 쓰면 (일부러 틀린 예제)
# 기본값 []는 def 줄이 실행될 때 **한 번만** 만들어진다. 호출할 때마다 새로 생기지 않는다.
def add_item(item, items=[]):
    items.append(item)
    return items


print(add_item("car"))
print(add_item("person"))
