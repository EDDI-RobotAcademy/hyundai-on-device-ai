# Lab 3 빌드. 컴파일러는 make 기본값 cc를 쓴다. 바꾸려면: make CC=clang

CFLAGS ?= -std=c11 -O2 -Wall -Wextra -Wpedantic -Wconversion -pthread

.PHONY: all clean

all: time_slice_observer thread_handoff

time_slice_observer: time_slice_observer.c
	$(CC) $(CFLAGS) $< -o $@

thread_handoff: thread_handoff.c
	$(CC) $(CFLAGS) $< -o $@

clean:
	rm -f time_slice_observer thread_handoff
