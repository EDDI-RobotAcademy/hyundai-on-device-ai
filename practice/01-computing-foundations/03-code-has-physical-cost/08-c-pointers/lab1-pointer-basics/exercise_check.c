/* C 연습 점검기의 공용 틀 구현. 계약은 exercise_check.h에 있다. */
#include "exercise_check.h"

#include <stdio.h>
#include <string.h>

enum {
    SHOWN_FAILURE_LIMIT = 5,      /* 함수마다 보여 줄 실패 사례 수 */
    FAILURE_TEXT_BYTES = 320
};

typedef struct {
    const char *function_name;
    int case_count;
    int passed_count;
    bool not_written;
    const char *unwritten_dependency;   /* 이 함수의 점검이 쓰는 다른 함수 중 아직 작성하지 않은 것 */
    int shown_failure_count;
    char shown_failures[SHOWN_FAILURE_LIMIT][FAILURE_TEXT_BYTES];
} FunctionCheck;

static FunctionCheck current_check;
static bool any_failure;
static bool output_prepared;

static void prepare_output(void)
{
    if (!output_prepared) {
        setvbuf(stdout, NULL, _IONBF, 0);   /* 학습자 코드가 멈춰도 어디까지 점검했는지 남게 한다 */
        output_prepared = true;
    }
}

static void finish_function(void)
{
    if (current_check.function_name == NULL) {
        return;
    }
    if (current_check.not_written) {
        printf(": 0/%d 통과\n    아직 작성하지 않았다 (EXERCISE_NOT_WRITTEN(); 줄을 지우고 작성한다)\n",
               current_check.case_count);
        any_failure = true;
    } else if (current_check.unwritten_dependency != NULL) {
        printf(": 0/%d 통과\n    먼저 %s를 작성한다 (이 함수의 점검이 그 함수를 쓴다)\n", current_check.case_count,
               current_check.unwritten_dependency);
        any_failure = true;
    } else {
        printf(": %d/%d 통과\n", current_check.passed_count, current_check.case_count);
        for (int i = 0; i < current_check.shown_failure_count; ++i) {
            printf("    [실패] %s\n", current_check.shown_failures[i]);
        }
        const int hidden_count = current_check.case_count - current_check.passed_count -
                                 current_check.shown_failure_count;
        if (hidden_count > 0) {
            printf("    ... 실패 %d개 더\n", hidden_count);
        }
        if (current_check.passed_count != current_check.case_count) {
            any_failure = true;
        }
    }
    memset(&current_check, 0, sizeof current_check);
}

void exercise_not_written(const char *function_name)
{
    if (current_check.function_name != NULL && function_name != NULL &&
        strcmp(current_check.function_name, function_name) != 0) {
        if (current_check.unwritten_dependency == NULL) {
            current_check.unwritten_dependency = function_name;
        }
        return;
    }
    current_check.not_written = true;
}

void check_function(const char *function_name)
{
    prepare_output();
    finish_function();
    current_check.function_name = function_name;
    printf("■ %s", function_name);
}

static void record_case(bool passed, const char *failure_text)
{
    ++current_check.case_count;
    if (passed) {
        ++current_check.passed_count;
        return;
    }
    if (current_check.shown_failure_count < SHOWN_FAILURE_LIMIT) {
        char *slot = current_check.shown_failures[current_check.shown_failure_count];
        snprintf(slot, FAILURE_TEXT_BYTES, "%s", failure_text);
        ++current_check.shown_failure_count;
    }
}

void check_that(bool passed, const char *description)
{
    record_case(passed, description);
}

void check_integer(long long expected, long long actual, const char *description)
{
    char failure_text[FAILURE_TEXT_BYTES];
    snprintf(failure_text, sizeof failure_text, "%s: 기대 %lld, 실제 %lld", description, expected, actual);
    record_case(expected == actual, failure_text);
}

void check_text(const char *expected, const char *actual, const char *description)
{
    char failure_text[FAILURE_TEXT_BYTES];
    const bool passed = expected != NULL && actual != NULL && strcmp(expected, actual) == 0;
    snprintf(failure_text, sizeof failure_text, "%s: 기대 %s, 실제 %s", description,
             expected != NULL ? expected : "(없음)", actual != NULL ? actual : "(없음)");
    record_case(passed, failure_text);
}

int check_summary(void)
{
    prepare_output();
    finish_function();
    return any_failure ? 1 : 0;
}
