# Lab 2 빌드: 연습 점검기
#   make check   array_exercises.c + 점검기를 빌드하고 실행한다
#   make clean   만든 실행 파일을 지운다
#
# 점검 틀(exercise_check.c, exercise_todo.h)은 Lab 1 폴더의 것을 쓴다.
# 컴파일러는 make 기본값 cc를 쓴다. 바꾸려면: make check CC=clang

CFLAGS ?= -std=c11 -O0 -g -Wall -Wextra -Wpedantic
SUPPORT := ../lab1-pointer-basics

CHECKER := check_array_exercises
SOURCES := array_exercises.c check_array_exercises.c $(SUPPORT)/exercise_check.c
HEADERS := array_exercises.h $(SUPPORT)/exercise_check.h $(SUPPORT)/exercise_todo.h

.PHONY: check clean

check: $(CHECKER)
	./$(CHECKER)

$(CHECKER): $(SOURCES) $(HEADERS)
	$(CC) $(CFLAGS) -I$(SUPPORT) $(SOURCES) -o $@

clean:
	rm -f $(CHECKER) $(CHECKER).exe
