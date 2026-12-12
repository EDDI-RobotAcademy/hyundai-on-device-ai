# 본문 12절 심화: copy()는 얕은 복사다. 바깥 리스트는 새로 생기지만 안쪽 리스트는 같은 객체다
frames = [[1, 2], [3]]
backup = frames.copy()
backup[0].append(9)
backup.append([7])
print(frames)
print(backup)
