# 흔한 실수: 반복하는 리스트에서 바로 지우면 항목을 건너뛴다 (일부러 틀린 예제)
# 목표는 "car"를 모두 지우는 것이다. 결과에 "car"가 남는 이유를 단계 표에서 찾는다.
labels = ["car", "car", "person"]
for label in labels:
    if label == "car":
        labels.remove(label)
print(labels)
