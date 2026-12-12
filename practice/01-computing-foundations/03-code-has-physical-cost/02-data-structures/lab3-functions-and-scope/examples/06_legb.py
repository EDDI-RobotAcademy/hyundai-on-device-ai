# 본문 18절: 이름을 찾는 순서 Local → Enclosing → Global → Built-in
message = "바깥"


def outer():
    message = "중간"

    def inner():
        print(message)

    inner()


outer()
print(len("abc"))
