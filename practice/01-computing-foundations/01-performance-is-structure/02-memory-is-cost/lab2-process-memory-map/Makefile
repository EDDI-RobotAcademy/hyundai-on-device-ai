# Lab 2 빌드.
#   memory_map    : -O0. 함수 호출 구조(main -> calculate -> add)를 소스 그대로 유지한다.
#   memory_map_O2 : -O2. 인라인 최적화가 Stack 프레임 배치를 어떻게 바꾸는지 비교한다.
# 컴파일러는 make 기본값 cc를 쓴다. 바꾸려면: make CC=clang

WARNING_FLAGS := -std=c11 -Wall -Wextra -Wpedantic -Wconversion

.PHONY: all clean

all: memory_map memory_map_O2

memory_map: memory_map.c
	$(CC) $(WARNING_FLAGS) -O0 $< -o $@

memory_map_O2: memory_map.c
	$(CC) $(WARNING_FLAGS) -O2 $< -o $@

clean:
	rm -f memory_map memory_map_O2
