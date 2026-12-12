# Lab 2 빌드. 컴파일러는 make 기본값 cc를 쓴다. 바꾸려면: make CC=clang
# 연속 읽기(bandwidth)는 최대 처리량을 보려는 것이므로 SIMD 자동 벡터화를 끄지 않는다.

CFLAGS ?= -std=c11 -O2 -Wall -Wextra -Wpedantic -Wconversion

.PHONY: all clean

all: memory_latency

memory_latency: memory_latency.c
	$(CC) $(CFLAGS) $< -o $@

clean:
	rm -f memory_latency
