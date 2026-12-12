# Lab 2 빌드. 컴파일러는 make 기본값 cc를 쓴다. 바꾸려면: make CC=clang
# -pthread: Windows(MSYS2)에서는 clock_nanosleep이 스레드 라이브러리(winpthreads)에 들어 있다. Linux에서는 영향 없다.

CFLAGS ?= -std=c11 -O2 -Wall -Wextra -Wpedantic -Wconversion -pthread

.PHONY: all clean

all: periodic_jitter

periodic_jitter: periodic_jitter.c
	$(CC) $(CFLAGS) $< -o $@

clean:
	rm -f periodic_jitter
