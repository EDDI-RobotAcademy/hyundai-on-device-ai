# 본문 12절: b = a는 복사가 아니다
a = [1, 2]
b = a
b.append(3)
print(a)
print(b)
