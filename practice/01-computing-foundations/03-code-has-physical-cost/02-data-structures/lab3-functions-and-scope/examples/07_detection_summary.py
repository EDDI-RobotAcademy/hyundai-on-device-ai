# 본문 20절: list, dict, 함수, set을 하나로 연결한다
# 실제 AI 추론이 아닌 설명용 데이터
detections = [
    {"label": "car", "confidence": 0.92},
    {"label": "person", "confidence": 0.88},
    {"label": "car", "confidence": 0.76},
]


def count_label(results, target):
    count = 0
    for item in results:
        if item["label"] == target:
            count += 1
    return count


car_count = count_label(detections, "car")
all_labels = [item["label"] for item in detections]
unique_labels = set(all_labels)

print("차량 수:", car_count)
print("객체 종류 수:", len(unique_labels))
print("객체 종류:", sorted(unique_labels))
