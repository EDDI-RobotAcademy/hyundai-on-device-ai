# Lab 3 빌드. 컴파일러는 make 기본값 cc를 쓴다. 바꾸려면: make CC=clang
# tsan: ThreadSanitizer로 race_counter의 데이터 경쟁을 찾는다. 컴파일러·플랫폼이 지원할 때만 동작한다
#       (MSYS2 UCRT64에는 런타임이 없다. 실패하면 worksheet에 NOT RUN으로 적는다).

CFLAGS ?= -std=c11 -O2 -Wall -Wextra -Wpedantic -Wconversion -pthread
TSAN_FLAGS = -std=c11 -O1 -g -fsanitize=thread -pthread

.PHONY: all tsan clean

all: thread_anatomy race_counter

thread_anatomy: thread_anatomy.c
	$(CC) $(CFLAGS) $< -o $@

race_counter: race_counter.c
	$(CC) $(CFLAGS) $< -o $@

tsan: race_counter.c
	$(CC) $(TSAN_FLAGS) $< -o race_counter_tsan

clean:
	rm -f thread_anatomy race_counter race_counter_tsan
