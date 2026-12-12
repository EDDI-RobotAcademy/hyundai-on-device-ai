# Lab 2 빌드. 컴파일러는 make 기본값 cc를 쓴다. 바꾸려면: make CC=clang

CFLAGS ?= -std=c11 -O2 -Wall -Wextra -Wpedantic -Wconversion

.PHONY: all clean

all: syscall_cost

syscall_cost: syscall_cost.c
	$(CC) $(CFLAGS) $< -o $@

clean:
	rm -f syscall_cost
