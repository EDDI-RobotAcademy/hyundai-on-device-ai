# Lab 4 빌드.
# -fno-tree-vectorize: 컴파일러가 independent 사슬을 SIMD 명령으로 묶으면
#   "같은 명령, 다른 의존성"이라는 실험 조건이 무너진다. 스칼라 명령만 비교하기 위해 끈다.
#   이 옵션을 뺐을 때 결과가 어떻게 바뀌는지도 실험해 볼 수 있다 (README 확장 과제).

# 컴파일러는 make 기본값 cc를 쓴다 (보통 gcc를 가리킨다). 바꾸려면: make CC=clang
# 주의: CC는 make에 이미 정의된 변수라서 "CC ?= gcc"라고 써도 적용되지 않는다.
CFLAGS ?= -std=c11 -O2 -Wall -Wextra -Wpedantic -Wconversion -fno-tree-vectorize

PROGRAM := dependency_chain

.PHONY: all assembly clean

all: $(PROGRAM)

$(PROGRAM): $(PROGRAM).c
	$(CC) $(CFLAGS) $< -o $@

# 측정 대상 반복문이 실제로 어떤 명령이 되었는지 확인한다 (Lab 1과 같은 방법).
assembly: $(PROGRAM).s

$(PROGRAM).s: $(PROGRAM).c
	$(CC) $(CFLAGS) -S $< -o $@

clean:
	rm -f $(PROGRAM) $(PROGRAM).s
