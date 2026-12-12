# Lab 3 빌드. 컴파일러는 make 기본값 cc를 쓴다. 바꾸려면: make CC=clang
# -fno-tree-vectorize: 원소를 하나씩 읽는 스칼라 명령으로 순서·간격의 영향만 비교한다.
# -O2를 유지한다: -O3는 반복문 순서를 바꾸는 최적화(loop interchange)를 켤 수 있어 열 방향 실험이 무의미해질 수 있다.

CFLAGS ?= -std=c11 -O2 -Wall -Wextra -Wpedantic -Wconversion -fno-tree-vectorize

PROGRAMS := matrix_order cache_line_stride

.PHONY: all clean

all: $(PROGRAMS)

%: %.c
	$(CC) $(CFLAGS) $< -o $@

clean:
	rm -f $(PROGRAMS)
