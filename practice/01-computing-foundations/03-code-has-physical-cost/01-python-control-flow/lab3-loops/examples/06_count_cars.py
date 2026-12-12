# 본문 18절: 미리 준비한 예시 분류 결과에서 "car"의 개수를 센다 (카메라나 AI 모델이 아니다)
labels = ["car", "person", "car", "bicycle"]
car_count = 0

for label in labels:
    if label == "car":
        car_count += 1

print("차량 수:", car_count)
