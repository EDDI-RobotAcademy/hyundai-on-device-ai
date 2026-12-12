# Lab 4-A 빌드.
# -fno-tree-vectorize: 원소를 하나씩 읽는 스칼라 명령만 비교한다.
#   SIMD로 여러 원소를 한 번에 읽게 되면 "한 번 읽기의 비용"을 해석하기 어려워진다.
# 컴파일러는 make 기본값 cc를 쓴다. 바꾸려면: make CC=clang

CFLAGS ?= -std=c11 -O2 -Wall -Wextra -Wpedantic -Wconversion -fno-tree-vectorize

.PHONY: all clean

all: access_pattern

access_pattern: access_pattern.c
	$(CC) $(CFLAGS) $< -o $@

clean:
	rm -f access_pattern
