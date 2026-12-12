# 본문 16절: 매개변수, 인자, 기본값
def greeting(name, times=1):
    for _ in range(times):
        print("안녕하세요,", name)


greeting("민수")
greeting("지연", times=2)


def add_item(item, items=None):
    if items is None:
        items = []
    items.append(item)
    return items


print(add_item("car"))
print(add_item("person"))
