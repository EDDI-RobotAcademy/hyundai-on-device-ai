# 본문 15절: print는 화면에 보여 주고, return은 호출한 쪽에 값을 돌려준다
def show_total(a, b):
    print(a + b)


def calculate_total(a, b):
    return a + b


value = show_total(3, 5)
print(value)

value = calculate_total(3, 5)
print(value * 2)
