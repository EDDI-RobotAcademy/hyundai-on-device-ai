# Lab 1 빌드: 연습 점검기
#   make check   pointer_exercises.c + 점검기를 빌드하고 실행한다
#   make clean   만든 실행 파일을 지운다
#
# 본문 17절의 경고 옵션을 켠다. 경고도 결과의 일부다. 경고를 끄지 않는다.
# 컴파일러는 make 기본값 cc를 쓴다. 바꾸려면: make check CC=clang

CFLAGS ?= -std=c11 -O0 -g -Wall -Wextra -Wpedantic

CHECKER := check_pointer_exercises
SOURCES := pointer_exercises.c check_pointer_exercises.c exercise_check.c
HEADERS := pointer_exercises.h exercise_check.h exercise_todo.h

.PHONY: check clean

check: $(CHECKER)
	./$(CHECKER)

$(CHECKER): $(SOURCES) $(HEADERS)
	$(CC) $(CFLAGS) $(SOURCES) -o $@

clean:
	rm -f $(CHECKER) $(CHECKER).exe
