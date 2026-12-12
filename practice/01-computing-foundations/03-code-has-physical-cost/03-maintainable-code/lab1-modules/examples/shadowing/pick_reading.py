# 본문 04절 주의: 같은 폴더에 random.py가 있으면 어떤 random을 가져올까? (일부러 틀린 예제)
import random

print("가져온 파일:", random.__file__)
readings = ["23.5", "52", "70"]
print("고른 값:", random.choice(readings))
