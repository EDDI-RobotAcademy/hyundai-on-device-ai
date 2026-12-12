# 본문 04절 주의: import할 모듈을 찾지 못하면 (일부러 틀린 예제)
# 이 폴더에는 rules.py가 없다. 어느 폴더에서 실행하든, 실행한 파일의 폴더에서 먼저 찾는다.
print("import 전")
from rules import classify_temperature

print(classify_temperature(53.2))
