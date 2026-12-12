# 본문 16절: break는 반복을 끝내고, continue는 이번 회차의 남은 줄만 건너뛴다
for number in range(1, 6):
    if number == 3:
        break
    print("break 예:", number)

for number in range(1, 6):
    if number == 3:
        continue
    print("continue 예:", number)
