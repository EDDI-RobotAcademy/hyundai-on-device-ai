# 본문 19절: 함수 안에서 append하면 바깥 리스트도 바뀐다
def add_score(scores):
    scores.append(90)


numbers = [70, 80]
add_score(numbers)
print(numbers)
