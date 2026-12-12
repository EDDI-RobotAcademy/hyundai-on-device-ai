# 본문 17절: assert는 "이 조건이 참이어야 한다"는 검증이다
# python3 01_assert.py      → 두 번째 assert에서 AssertionError
# python3 -O 01_assert.py   → assert가 꺼져서 두 줄 모두 출력된다. 그래서 입력 검증에는 assert를 쓰지 않는다
assert 2 + 3 == 5
print("첫 번째 assert 통과")

assert 2 + 3 == 6, "2 + 3은 6이 아니다"
print("두 번째 assert 다음 줄")
