/*
 * 연습 파일의 "아직 작성하지 않았다" 표시 (모듈 3 · 8차시 공용).
 *
 * 시작 파일의 각 함수에는 EXERCISE_NOT_WRITTEN(); 줄이 있다. 함수를 작성할 때 이 줄을 지운다.
 * 점검기는 이 줄이 실행된 함수를 "아직 작성하지 않았다"로 보고한다 (Python 실습의 NotImplementedError와 같은 역할).
 * 정의는 점검기(exercise_check.c)에 있다.
 */
#ifndef EXERCISE_TODO_H
#define EXERCISE_TODO_H

void exercise_not_written(const char *function_name);

#define EXERCISE_NOT_WRITTEN() exercise_not_written(__func__)

#endif
