# Lab 2 빌드. 컴파일러는 make 기본값 cc를 쓴다. 바꾸려면: make CC=clang
# Linux에서는 fork/execve 경로, Windows(MSYS2)에서는 CreateProcess 경로가 빌드된다.

CFLAGS ?= -std=c11 -O2 -Wall -Wextra -Wpedantic -Wconversion

.PHONY: all clean

all: process_lifecycle

process_lifecycle: process_lifecycle.c
	$(CC) $(CFLAGS) $< -o $@

clean:
	rm -f process_lifecycle
