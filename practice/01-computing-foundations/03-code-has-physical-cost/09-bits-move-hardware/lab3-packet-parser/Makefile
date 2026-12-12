# Lab 3 빌드
#   make check               sensor_packet.c + 점검기를 빌드하고 실행한다
#   make demo                학습자의 파서로 본문 20절의 일곱 사례를 출력한다
#   make assert-demo         본문 22절의 assert 예제
#   make assert-fail         틀린 assert를 하나 더해 멈추는 것을 본다
#   make assert-fail-ndebug  같은 코드를 -DNDEBUG로 빌드하면 assert가 사라진다
#   make clean
#
# 점검 틀(exercise_check.c, exercise_todo.h)은 모듈 3 · 8차시 Lab 1 폴더의 것을 쓴다.
# 컴파일러는 make 기본값 cc를 쓴다. 바꾸려면: make check CC=clang

CFLAGS ?= -std=c11 -O0 -g -Wall -Wextra -Wpedantic
SUPPORT := ../../08-c-pointers/lab1-pointer-basics

CHECKER := check_sensor_packet
SOURCES := sensor_packet.c check_sensor_packet.c $(SUPPORT)/exercise_check.c
HEADERS := sensor_packet.h $(SUPPORT)/exercise_check.h $(SUPPORT)/exercise_todo.h

.PHONY: check demo assert-demo assert-fail assert-fail-ndebug clean

check: $(CHECKER)
	./$(CHECKER)

$(CHECKER): $(SOURCES) $(HEADERS)
	$(CC) $(CFLAGS) -I$(SUPPORT) $(SOURCES) -o $@

demo: packet_demo
	./packet_demo

packet_demo: packet_demo.c sensor_packet.c $(HEADERS)
	$(CC) $(CFLAGS) -I$(SUPPORT) packet_demo.c sensor_packet.c $(SUPPORT)/exercise_check.c -o $@

assert-demo: assert_demo
	./assert_demo; echo "종료 상태 $$?"

assert_demo: assert_demo.c
	$(CC) $(CFLAGS) $< -o $@

assert-fail: assert_demo_failing
	./assert_demo_failing; echo "종료 상태 $$?"

assert_demo_failing: assert_demo.c
	$(CC) $(CFLAGS) -DSHOW_FAILING_ASSERT $< -o $@

assert-fail-ndebug: assert_demo_ndebug
	./assert_demo_ndebug; echo "종료 상태 $$?"

assert_demo_ndebug: assert_demo.c
	$(CC) $(CFLAGS) -DSHOW_FAILING_ASSERT -DNDEBUG $< -o $@

clean:
	rm -f $(CHECKER) packet_demo assert_demo assert_demo_failing assert_demo_ndebug *.exe
