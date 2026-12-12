# Lab 3 빌드
#   make                 pointer_faults_plain (일반 빌드)과 pointer_faults_asan (AddressSanitizer + UBSan)
#   make check           sample_buffer.c 점검기 (할당 추적기를 --wrap 링커 옵션으로 연결)
#   make check-asan      같은 점검기를 AddressSanitizer로 (Linux. 해제 후 읽기·범위 밖 읽기까지 잡는다)
#   make clean
#
# -O0 -g: 결함 코드가 최적화로 바뀌거나 사라지지 않게 하고, 보고서에 소스 줄 번호가 나오게 한다.
# pointer_faults.c는 의도적 결함을 담고 있어 경고가 난다. 그 경고가 "도구가 찾아낸 증거"다. 경고를 끄지 않는다.
# 컴파일러는 make 기본값 cc를 쓴다. 바꾸려면: make CC=clang
# Windows의 MSYS2 UCRT64에는 sanitizer 런타임이 없어 *_asan, check-asan 빌드가 실패한다 (README 참고).

CFLAGS ?= -std=c11 -O0 -g -Wall -Wextra -Wpedantic
SANITIZER_FLAGS := -fsanitize=address,undefined -fno-omit-frame-pointer
WRAP_FLAGS := -Wl,--wrap=malloc,--wrap=calloc,--wrap=realloc,--wrap=free
SUPPORT := ../lab1-pointer-basics

CHECKER := check_sample_buffer
CHECK_SOURCES := sample_buffer.c check_sample_buffer.c allocation_tracker.c $(SUPPORT)/exercise_check.c
CHECK_HEADERS := sample_buffer.h allocation_tracker.h $(SUPPORT)/exercise_check.h $(SUPPORT)/exercise_todo.h

.PHONY: all check check-asan clean

all: pointer_faults_plain pointer_faults_asan

pointer_faults_plain: pointer_faults.c
	$(CC) $(CFLAGS) $< -o $@

pointer_faults_asan: pointer_faults.c
	$(CC) $(CFLAGS) $(SANITIZER_FLAGS) $< -o $@

check: $(CHECKER)
	./$(CHECKER)

$(CHECKER): $(CHECK_SOURCES) $(CHECK_HEADERS)
	$(CC) $(CFLAGS) -I$(SUPPORT) $(CHECK_SOURCES) $(WRAP_FLAGS) -o $@

check-asan: $(CHECKER)_asan
	./$(CHECKER)_asan

$(CHECKER)_asan: $(CHECK_SOURCES) $(CHECK_HEADERS)
	$(CC) $(CFLAGS) $(SANITIZER_FLAGS) -I$(SUPPORT) $(CHECK_SOURCES) $(WRAP_FLAGS) -o $@

clean:
	rm -f pointer_faults_plain pointer_faults_asan $(CHECKER) $(CHECKER)_asan *.exe
