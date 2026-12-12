/*
 * C 연습 점검기의 공용 틀 (모듈 3 · 8차시 Lab 1~4).
 *
 * 사용 순서: check_function("이름") → check_that / check_integer / check_text 를 사례마다 → 다음 check_function
 *            → 마지막에 return check_summary();
 * 출력 형식은 Python 실습의 점검기와 같다: "■ 함수 이름: 통과 수/사례 수 통과"와 실패한 사례.
 * 표준 출력을 버퍼 없이 쓰므로, 학습자 코드가 사례 도중에 멈추면 "■ 함수 이름" 뒤가 비어 있다.
 */
#ifndef EXERCISE_CHECK_H
#define EXERCISE_CHECK_H

#include <stdbool.h>

#include "exercise_todo.h"

/* 새 함수의 사례 묶음을 시작한다. 이전 묶음의 결과를 출력한다. */
void check_function(const char *function_name);

/* 사례 하나. description은 "어떤 입력에서 무엇을 기대하는가"를 적는다. */
void check_that(bool passed, const char *description);
void check_integer(long long expected, long long actual, const char *description);
void check_text(const char *expected, const char *actual, const char *description);

/* 마지막 묶음을 출력하고 종료 코드를 돌려준다: 0 모두 통과, 1 통과하지 못한 사례가 있음. */
int check_summary(void);

#endif
