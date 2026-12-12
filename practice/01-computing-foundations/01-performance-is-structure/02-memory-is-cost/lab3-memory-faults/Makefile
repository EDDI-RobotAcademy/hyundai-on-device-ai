# Lab 3 빌드: 같은 소스를 두 가지로 빌드해 비교한다.
#   memory_faults_plain : 검사 도구 없음. 결함이 있어도 조용히 "성공"할 수 있다.
#   memory_faults_asan  : AddressSanitizer + UndefinedBehaviorSanitizer. 결함을 발견하면 보고하고 멈춘다.
#
# -O0 -g : 결함 코드가 최적화로 바뀌거나 사라지지 않게 하고, 보고서에 소스 줄 번호가 나오게 한다.
# 컴파일러는 make 기본값 cc를 쓴다. 바꾸려면: make CC=clang
#
# 이 파일은 의도적 결함을 담고 있으므로 GCC가 -Wuse-after-free 등 경고를 낼 수 있다.
# 그 경고 자체가 "도구가 찾아낸 증거"다. 경고를 끄지 않는다.

CFLAGS ?= -std=c11 -O0 -g -Wall -Wextra -Wpedantic
SANITIZER_FLAGS := -fsanitize=address,undefined -fno-omit-frame-pointer

SOURCE := memory_faults.c

.PHONY: all clean

all: memory_faults_plain memory_faults_asan

memory_faults_plain: $(SOURCE)
	$(CC) $(CFLAGS) $< -o $@

memory_faults_asan: $(SOURCE)
	$(CC) $(CFLAGS) $(SANITIZER_FLAGS) $< -o $@

clean:
	rm -f memory_faults_plain memory_faults_asan
