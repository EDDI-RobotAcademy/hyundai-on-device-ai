# 본문 12절: copy()는 새 리스트를 만든다
a = [1, 2]
b = a.copy()
b.append(3)
print(a)
print(b)
print(a is b)
