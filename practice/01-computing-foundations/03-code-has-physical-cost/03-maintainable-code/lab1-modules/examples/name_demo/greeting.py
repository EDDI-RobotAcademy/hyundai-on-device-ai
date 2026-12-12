# 본문 07절: 이 파일을 직접 실행할 때와 import할 때 __name__이 다르다
print("greeting.py 맨 위 줄 실행, __name__ =", repr(__name__))


def say_hello(name):
    return f"안녕하세요, {name}"


def main():
    print(say_hello("민수"))


if __name__ == "__main__":
    main()
