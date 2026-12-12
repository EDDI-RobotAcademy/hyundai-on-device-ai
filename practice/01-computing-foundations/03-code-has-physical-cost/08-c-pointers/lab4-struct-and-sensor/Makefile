# Lab 4 빌드
#   make layout   struct_layout을 빌드하고 실행한다 (구조체 크기·패딩·바이트)
#   make check    sensor.c + 점검기를 빌드하고 실행한다
#   make clean
#
# 점검 틀(exercise_check.c, exercise_todo.h)은 Lab 1 폴더의 것을 쓴다.
# 컴파일러는 make 기본값 cc를 쓴다. 바꾸려면: make check CC=clang

CFLAGS ?= -std=c11 -O0 -g -Wall -Wextra -Wpedantic
SUPPORT := ../lab1-pointer-basics

CHECKER := check_sensor
SOURCES := sensor.c check_sensor.c $(SUPPORT)/exercise_check.c
HEADERS := sensor.h $(SUPPORT)/exercise_check.h $(SUPPORT)/exercise_todo.h

.PHONY: layout check clean

layout: struct_layout
	./struct_layout

struct_layout: struct_layout.c
	$(CC) $(CFLAGS) $< -o $@

check: $(CHECKER)
	./$(CHECKER)

$(CHECKER): $(SOURCES) $(HEADERS)
	$(CC) $(CFLAGS) -I$(SUPPORT) $(SOURCES) -o $@

clean:
	rm -f struct_layout $(CHECKER) *.exe
