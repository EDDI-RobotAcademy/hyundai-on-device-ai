# 본문 17절: 같은 이름, 다른 범위
name = "전역"


def show_name():
    name = "지역"
    print(name)


show_name()
print(name)

tax_rate = 0.1


def price_with_tax(price):
    return price * (1 + tax_rate)


print(price_with_tax(1000))
