# Lab 4-B 빌드. 컴파일러는 make 기본값 cc를 쓴다. 바꾸려면: make CC=clang
# -pthread: POSIX 스레드 라이브러리를 사용한다.

CFLAGS ?= -std=c11 -O2 -Wall -Wextra -Wpedantic -Wconversion -pthread

.PHONY: all clean

all: sustained_load

sustained_load: sustained_load.c
	$(CC) $(CFLAGS) $< -o $@

clean:
	rm -f sustained_load
