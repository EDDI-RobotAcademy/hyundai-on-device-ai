/* 점검기용 할당 추적기 구현. 계약은 allocation_tracker.h에 있다. */
#include "allocation_tracker.h"

#include <stdbool.h>
#include <stdint.h>

enum {
    TRACKED_BLOCK_LIMIT = 256,      /* 점검 사례 하나에서 동시에 살아 있는 블록 수의 상한 */
    FREED_HISTORY_LIMIT = 256
};

/* 링커가 --wrap으로 연결하는 원래 함수들 */
void *__real_malloc(size_t size);
void *__real_calloc(size_t count, size_t size);
void *__real_realloc(void *block, size_t size);
void __real_free(void *block);

static bool tracking;
static size_t fail_at_attempt_number;
static size_t attempt_count;
static size_t invalid_free_count;
static void *live_blocks[TRACKED_BLOCK_LIMIT];
static size_t live_count;
static void *freed_blocks[FREED_HISTORY_LIMIT];
static size_t freed_next_slot;

static void forget_freed(void *block)
{
    for (size_t i = 0u; i < FREED_HISTORY_LIMIT; ++i) {
        if (freed_blocks[i] == block) {
            freed_blocks[i] = NULL;
        }
    }
}

static bool remove_live(void *block)
{
    for (size_t i = 0u; i < live_count; ++i) {
        if (live_blocks[i] == block) {
            live_blocks[i] = live_blocks[live_count - 1u];
            --live_count;
            return true;
        }
    }
    return false;
}

static bool was_freed(const void *block)
{
    for (size_t i = 0u; i < FREED_HISTORY_LIMIT; ++i) {
        if (freed_blocks[i] == block) {
            return true;
        }
    }
    return false;
}

static void remember_live(void *block)
{
    forget_freed(block);            /* 같은 주소가 다시 할당될 수 있다 */
    if (live_count < TRACKED_BLOCK_LIMIT) {
        live_blocks[live_count++] = block;
    }
}

static void remember_freed(void *block)
{
    freed_blocks[freed_next_slot] = block;
    freed_next_slot = (freed_next_slot + 1u) % FREED_HISTORY_LIMIT;
}

/* 추적 중이면 시도를 세고, 이번 시도를 실패시켜야 하면 true */
static bool count_attempt_and_fail(void)
{
    if (!tracking) {
        return false;
    }
    ++attempt_count;
    return attempt_count == fail_at_attempt_number;
}

void *__wrap_malloc(size_t size);
void *__wrap_calloc(size_t count, size_t size);
void *__wrap_realloc(void *block, size_t size);
void __wrap_free(void *block);

void *__wrap_malloc(size_t size)
{
    if (count_attempt_and_fail()) {
        return NULL;
    }
    void *block = __real_malloc(size);
    if (tracking && block != NULL) {
        remember_live(block);
    }
    return block;
}

void *__wrap_calloc(size_t count, size_t size)
{
    if (count_attempt_and_fail()) {
        return NULL;
    }
    void *block = __real_calloc(count, size);
    if (tracking && block != NULL) {
        remember_live(block);
    }
    return block;
}

void *__wrap_realloc(void *block, size_t size)
{
    if (count_attempt_and_fail()) {
        return NULL;                /* 실패하면 원래 블록은 그대로 살아 있다 */
    }
    void *resized = __real_realloc(block, size);
    if (tracking && resized != NULL) {
        if (block != NULL && remove_live(block) && resized != block) {
            remember_freed(block);
        }
        remember_live(resized);
    }
    return resized;
}

void __wrap_free(void *block)
{
    if (block == NULL) {
        return;
    }
    if (tracking) {
        if (remove_live(block)) {
            remember_freed(block);
        } else if (was_freed(block)) {
            ++invalid_free_count;   /* 두 번째 해제: 실제 free를 부르지 않는다 */
            return;
        }
    }
    __real_free(block);
}

void allocation_tracking_start(size_t fail_at_attempt)
{
    tracking = true;
    fail_at_attempt_number = fail_at_attempt;
    attempt_count = 0u;
    invalid_free_count = 0u;
    live_count = 0u;
    freed_next_slot = 0u;
    for (size_t i = 0u; i < FREED_HISTORY_LIMIT; ++i) {
        freed_blocks[i] = NULL;
    }
}

void allocation_tracking_stop(void)
{
    tracking = false;
}

size_t allocation_attempt_count(void)
{
    return attempt_count;
}

size_t allocation_live_count(void)
{
    return live_count;
}

size_t allocation_invalid_free_count(void)
{
    return invalid_free_count;
}
