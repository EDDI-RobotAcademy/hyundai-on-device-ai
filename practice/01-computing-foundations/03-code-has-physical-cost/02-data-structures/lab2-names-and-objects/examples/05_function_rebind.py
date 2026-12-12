# 본문 19절: 함수 안에서 이름을 새 리스트에 연결하면 바깥 리스트는 그대로다
def replace_scores(scores):
    scores = [90]


numbers = [70, 80]
replace_scores(numbers)
print(numbers)
