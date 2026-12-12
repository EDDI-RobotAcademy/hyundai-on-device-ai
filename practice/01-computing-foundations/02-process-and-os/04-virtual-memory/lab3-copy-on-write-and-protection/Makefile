# Lab 3 빌드. 컴파일러는 make 기본값 cc를 쓴다. 바꾸려면: make CC=clang

CFLAGS ?= -std=c11 -O2 -Wall -Wextra -Wpedantic -Wconversion

# Windows(MSYS2)에서는 GetProcessMemoryInfo가 psapi에 있다
ifeq ($(OS),Windows_NT)
LDLIBS += -lpsapi
endif

.PHONY: all clean

all: memory_protection

memory_protection: memory_protection.c
	$(CC) $(CFLAGS) $< -o $@ $(LDLIBS)

clean:
	rm -f memory_protection
