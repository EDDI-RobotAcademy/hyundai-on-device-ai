/*
 * Lab 3-B: 실행 대상을 바꾸는 데 드는 시간 (본문 08~10절).
 *
 * 스레드 두 개가 "차례(turn)"를 주고받는다. 자기 차례가 아니면 조건 변수에서 잠들고(Waiting),
 * 차례를 넘길 때 상대를 깨운다. 왕복 rounds번 = 넘겨주기(handoff) 2 × rounds번.
 *
 * pin  : 프로세스를 CPU 하나에 고정 → 넘겨줄 때마다 같은 코어에서 문맥 교환이 일어난다
 * free : 두 스레드가 다른 코어에 있을 수 있다 → 잠든 상대를 다른 코어에서 깨우는 비용
 *
 * 측정값 = 잠금, 깨우기(시스템 콜), 스케줄러 선택, 문맥 저장·복원을 모두 합친 시간이다.
 * 순수한 "레지스터 저장·복원" 시간만 따로 잴 수는 없다. 캐시가 다시 채워지는 간접 비용(본문 10절)은
 * 이 작은 실험에는 거의 나타나지 않는다: 두 스레드가 쓰는 데이터가 아주 작기 때문이다.
 *
 * 사용법: thread_handoff [rounds 1000~1000000] [pin|free]   (기본 100000 pin)
 */
#if defined(__linux__)
#define _GNU_SOURCE /* sched_setaffinity, CPU_SET */
#elif !defined(_WIN32)
#define _POSIX_C_SOURCE 200809L
#endif

#include <errno.h>
#include <pthread.h>
#include <sched.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#if defined(_WIN32)
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#endif

static const long MIN_ROUNDS = 1000;
static const long MAX_ROUNDS = 1000000;
static const long DEFAULT_ROUNDS = 100000;
static const uint64_t NANOSECONDS_PER_SECOND = 1000000000u;
enum { NOBODY_TURN = -1, PLAYER_COUNT = 2 };

typedef struct {
    pthread_mutex_t mutex;
    pthread_cond_t turn_changed;
    int turn; /* 다음에 진행할 스레드 번호 (0 또는 1). NOBODY_TURN이면 아직 시작 전. mutex로 보호 */
    long rounds;
} handoff_channel;

typedef struct {
    handoff_channel *channel;
    int player;
    int failed;
} handoff_player;

static int read_monotonic_timestamp_ns(uint64_t *timestamp_ns)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) {
        return -1;
    }
    *timestamp_ns = (uint64_t)now.tv_sec * NANOSECONDS_PER_SECOND + (uint64_t)now.tv_nsec;
    return 0;
}

static void *play_handoff(void *player_pointer)
{
    handoff_player *player = player_pointer;
    handoff_channel *channel = player->channel;
    for (long round = 0; round < channel->rounds; ++round) {
        if (pthread_mutex_lock(&channel->mutex) != 0) {
            player->failed = 1;
            return NULL;
        }
        while (channel->turn != player->player) {
            pthread_cond_wait(&channel->turn_changed, &channel->mutex);
        }
        channel->turn = 1 - player->player;
        pthread_cond_signal(&channel->turn_changed);
        pthread_mutex_unlock(&channel->mutex);
    }
    return NULL;
}

static int pin_process_to_one_cpu(void)
{
#if defined(__linux__)
    cpu_set_t allowed;
    CPU_ZERO(&allowed);
    if (sched_getaffinity(0, sizeof allowed, &allowed) != 0) {
        return -1;
    }
    for (int cpu = 0; cpu < CPU_SETSIZE; ++cpu) {
        if (CPU_ISSET(cpu, &allowed)) {
            cpu_set_t single;
            CPU_ZERO(&single);
            CPU_SET(cpu, &single);
            return sched_setaffinity(0, sizeof single, &single) == 0 ? cpu : -1;
        }
    }
    return -1;
#elif defined(_WIN32)
    DWORD_PTR process_mask = 0;
    DWORD_PTR system_mask = 0;
    if (!GetProcessAffinityMask(GetCurrentProcess(), &process_mask, &system_mask) || process_mask == 0) {
        return -1;
    }
    const DWORD_PTR lowest_bit = process_mask & (~process_mask + 1u);
    if (!SetProcessAffinityMask(GetCurrentProcess(), lowest_bit)) {
        return -1;
    }
    int cpu = 0;
    for (DWORD_PTR remaining = lowest_bit; remaining > 1u; remaining >>= 1u) {
        cpu += 1;
    }
    return cpu;
#else
    return -1;
#endif
}

static int parse_bounded_long(const char *number_text, long minimum, long maximum, long *parsed_number)
{
    if (number_text[0] == '\0') {
        return -1;
    }
    char *parse_end = NULL;
    errno = 0;
    const long candidate = strtol(number_text, &parse_end, 10);
    if (errno != 0 || parse_end == number_text || *parse_end != '\0' || candidate < minimum ||
        candidate > maximum) {
        return -1;
    }
    *parsed_number = candidate;
    return 0;
}

int main(int argc, char *argv[])
{
    long rounds = DEFAULT_ROUNDS;
    if (argc > 3 || (argc > 1 && parse_bounded_long(argv[1], MIN_ROUNDS, MAX_ROUNDS, &rounds) != 0) ||
        (argc > 2 && strcmp(argv[2], "pin") != 0 && strcmp(argv[2], "free") != 0)) {
        fprintf(stderr, "사용법: %s [rounds %ld~%ld] [pin|free]\n", argv[0], MIN_ROUNDS, MAX_ROUNDS);
        return EXIT_FAILURE;
    }
    const int pin_requested = argc <= 2 || strcmp(argv[2], "pin") == 0;
    if (pin_requested) {
        const int pinned_cpu = pin_process_to_one_cpu();
        if (pinned_cpu < 0) {
            fprintf(stderr, "CPU 고정 실패. free로 다시 실행한다\n");
            return EXIT_FAILURE;
        }
        printf("배치: CPU %d 하나에 고정 (넘겨줄 때마다 같은 코어에서 문맥 교환)\n", pinned_cpu);
    } else {
        printf("배치: 운영체제가 선택 (다른 코어의 스레드를 깨울 수 있다)\n");
    }

    handoff_channel channel;
    memset(&channel, 0, sizeof channel);
    if (pthread_mutex_init(&channel.mutex, NULL) != 0) {
        return EXIT_FAILURE;
    }
    if (pthread_cond_init(&channel.turn_changed, NULL) != 0) {
        pthread_mutex_destroy(&channel.mutex);
        return EXIT_FAILURE;
    }
    channel.turn = NOBODY_TURN;
    channel.rounds = rounds;

    handoff_player players[PLAYER_COUNT];
    pthread_t threads[PLAYER_COUNT];
    int created_count = 0;
    int status = EXIT_SUCCESS;
    for (int i = 0; i < PLAYER_COUNT; ++i) {
        players[i] = (handoff_player){.channel = &channel, .player = i, .failed = 0};
        if (pthread_create(&threads[i], NULL, play_handoff, &players[i]) != 0) {
            fprintf(stderr, "스레드 생성 실패\n");
            status = EXIT_FAILURE;
            break;
        }
        created_count += 1;
    }

    uint64_t start_ns = 0;
    uint64_t finish_ns = 0;
    if (status == EXIT_SUCCESS && read_monotonic_timestamp_ns(&start_ns) != 0) {
        status = EXIT_FAILURE;
    }
    if (status == EXIT_SUCCESS) {
        pthread_mutex_lock(&channel.mutex);
        channel.turn = 0; /* 시작 */
        pthread_cond_broadcast(&channel.turn_changed);
        pthread_mutex_unlock(&channel.mutex);
    } else if (created_count > 0) {
        /* 한쪽만 만들어졌으면 혼자서는 끝낼 수 없다: 상대 없이 기다리지 않도록 프로그램을 끝낸다 */
        fprintf(stderr, "상대 스레드가 없어 종료한다\n");
        exit(EXIT_FAILURE);
    }
    for (int i = 0; i < created_count; ++i) {
        pthread_join(threads[i], NULL);
        if (players[i].failed) {
            status = EXIT_FAILURE;
        }
    }
    if (status == EXIT_SUCCESS && read_monotonic_timestamp_ns(&finish_ns) != 0) {
        status = EXIT_FAILURE;
    }
    pthread_cond_destroy(&channel.turn_changed);
    pthread_mutex_destroy(&channel.mutex);
    if (status != EXIT_SUCCESS) {
        return status;
    }

    const double elapsed_ns = (double)(finish_ns - start_ns);
    const double handoff_count = 2.0 * (double)rounds;
    printf("왕복 %ld번 (넘겨주기 %.0f번), 전체 %.1f ms\n", rounds, handoff_count, elapsed_ns / 1e6);
    printf("넘겨주기 1번 평균 %.0f ns (= 잠금 + 깨우기 + 스케줄러 선택 + 문맥 저장·복원)\n", elapsed_ns / handoff_count);
    return EXIT_SUCCESS;
}
