/*
 * 점검기용 할당 추적기 (Lab 3). 학습자 코드의 malloc·calloc·realloc·free 호출을 세고, 할당 실패를 흉내 낸다.
 *
 * 링커 옵션 -Wl,--wrap=malloc,--wrap=calloc,--wrap=realloc,--wrap=free 로 빌드해야 한다 (Makefile의 check).
 * 이 옵션은 GNU ld와 lld가 지원한다 (Linux, Windows의 MSYS2). macOS의 ld는 지원하지 않는다.
 *
 * 추적은 allocation_tracking_start()와 allocation_tracking_stop() 사이에서만 한다.
 * 추적 중 해제된 주소를 다시 free하면 실제 free를 부르지 않고 "잘못된 해제"로 센다 (정의되지 않은 동작을 피한다).
 */
#ifndef ALLOCATION_TRACKER_H
#define ALLOCATION_TRACKER_H

#include <stddef.h>

/* 추적을 시작한다. 이전 기록을 지운다. fail_at_attempt가 n(≥1)이면 n번째 할당 시도가 NULL을 돌려준다. 0이면 실패시키지 않는다. */
void allocation_tracking_start(size_t fail_at_attempt);
void allocation_tracking_stop(void);

size_t allocation_attempt_count(void);   /* 추적 중 할당 시도 수 (실패시킨 것 포함) */
size_t allocation_live_count(void);      /* 추적 중 할당하고 아직 해제하지 않은 블록 수 */
size_t allocation_invalid_free_count(void); /* 이미 해제한 주소를 다시 해제한 횟수 */

#endif
