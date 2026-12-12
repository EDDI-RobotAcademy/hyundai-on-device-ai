# 본문 04, 07절: greeting.py를 import해서 함수만 쓴다
import greeting

print("use_greeting.py의 __name__ =", repr(__name__))
print(greeting.say_hello("지연"))
