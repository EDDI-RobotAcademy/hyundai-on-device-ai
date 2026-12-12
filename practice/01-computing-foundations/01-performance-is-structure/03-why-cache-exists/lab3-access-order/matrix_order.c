/*
 * Lab 3-A: 같은 행렬, 같은 덧셈, 다른 순회 순서 (본문 09절).
 *
 * C의 2차원 배열은 행 우선(row-major)으로 저장된다. N x N int32 행렬의 모든 원소를 더하는데
 *   row_first    : matrix[0][0], matrix[0][1], ...   (연속된 주소)
 *   column_first : matrix[0][0], matrix[1][0], ...   (한 행 길이만큼 건너뛴 주소)
 *   column_padded: column_first와 같지만 각 행 끝에 원소 1개를 덧붙여 행 길이를 N+1로 만든 배열
 * 순서로 읽는다. column_padded는 Lab 1 시뮬레이터의 "패딩 한 칸이 충돌 미스를 없앤다"는 예측을 실측으로 검증한다.
 *
 * 대상: Linux (Raspberry Pi OS, Jetson Linux), GCC/Clang, C11 + POSIX clock_gettime.
 * 사용법: matrix_order [matrix_size ...]   (인자가 없으면 64, 256, 1024, 2048)
 */
#define _POSIX_C_SOURCE 199309L

#include <errno.h>
#include <inttypes.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

enum { REPETITION_COUNT = 3, MAX_SIZE_COUNT = 16 };

static const uint64_t NANOSECONDS_PER_SECOND = 1000000000u;
static const uint64_t MIN_MATRIX_SIZE = 8u;
static const uint64_t MAX_MATRIX_SIZE = 8192u; /* 8192 x 8193 x 4 B ≈ 256 MiB */
static const uint64_t MIN_READS_PER_MEASUREMENT = 64u * 1024u * 1024u;
static const uint64_t DEFAULT_MATRIX_SIZES[] = {64u, 256u, 1024u, 2048u};

typedef enum { TRAVERSAL_ROW_FIRST, TRAVERSAL_COLUMN_FIRST } traversal_order;

/* 행렬 보기: 같은 버퍼를 row_stride(한 행이 차지하는 원소 수)로 해석한다. */
typedef struct {
    const int32_t *elements;
    size_t matrix_size;
    size_t row_stride;
} matrix_view;

static int read_monotonic_timestamp_ns(uint64_t *timestamp_ns)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) {
        return -1;
    }
    *timestamp_ns = (uint64_t)now.tv_sec * NANOSECONDS_PER_SECOND + (uint64_t)now.tv_nsec;
    return 0;
}

static int64_t sum_row_first(matrix_view view)
{
    int64_t running_total = 0;
    for (size_t row = 0u; row < view.matrix_size; ++row) {
        for (size_t column = 0u; column < view.matrix_size; ++column) {
            running_total += view.elements[row * view.row_stride + column];
        }
    }
    return running_total;
}

static int64_t sum_column_first(matrix_view view)
{
    int64_t running_total = 0;
    for (size_t column = 0u; column < view.matrix_size; ++column) {
        for (size_t row = 0u; row < view.matrix_size; ++row) {
            running_total += view.elements[row * view.row_stride + column];
        }
    }
    return running_total;
}

static int64_t sum_matrix(matrix_view view, traversal_order order)
{
    return (order == TRAVERSAL_ROW_FIRST) ? sum_row_first(view) : sum_column_first(view);
}

static int compare_doubles(const void *left_pointer, const void *right_pointer)
{
    const double left_value = *(const double *)left_pointer;
    const double right_value = *(const double *)right_pointer;
    return (left_value > right_value) - (left_value < right_value);
}

/* warm-up 1회 후 REPETITION_COUNT회 측정해 원소당 ns의 median을 돌려준다. 실패 시 -1. */
static int measure_traversal(matrix_view view, traversal_order order, uint64_t pass_count,
                             double *ns_per_element, int64_t *checksum)
{
    double samples_ns[REPETITION_COUNT];
    const int64_t single_pass_total = sum_matrix(view, order);
    const double element_reads = (double)view.matrix_size * (double)view.matrix_size * (double)pass_count;

    for (size_t repetition = 0u; repetition < REPETITION_COUNT; ++repetition) {
        uint64_t start_ns = 0u;
        uint64_t finish_ns = 0u;
        int64_t pass_total = 0;
        if (read_monotonic_timestamp_ns(&start_ns) != 0) {
            return -1;
        }
        for (uint64_t pass = 0u; pass < pass_count; ++pass) {
            pass_total += sum_matrix(view, order);
        }
        if (read_monotonic_timestamp_ns(&finish_ns) != 0) {
            return -1;
        }
        if (pass_total != single_pass_total * (int64_t)pass_count) {
            fprintf(stderr, "합계 불일치: 측정 코드 오류\n");
            return -1;
        }
        samples_ns[repetition] = (double)(finish_ns - start_ns) / element_reads;
    }
    qsort(samples_ns, REPETITION_COUNT, sizeof samples_ns[0], compare_doubles);
    *ns_per_element = samples_ns[REPETITION_COUNT / 2];
    *checksum = single_pass_total;
    return 0;
}

/* 크기 하나에 대해 세 가지 순회를 측정하고 한 줄로 출력한다. 성공 시 0, 실패 시 -1. 버퍼는 항상 해제한다. */
static int compare_orders_for_size(size_t matrix_size)
{
    const size_t padded_stride = matrix_size + 1u;
    int32_t *matrix_buffer = malloc(matrix_size * padded_stride * sizeof *matrix_buffer);
    if (matrix_buffer == NULL) {
        fprintf(stderr, "%zu x %zu 행렬을 할당하지 못했다\n", matrix_size, padded_stride);
        return -1;
    }
    for (size_t i = 0u; i < matrix_size * padded_stride; ++i) {
        matrix_buffer[i] = (int32_t)(i % 1000u);
    }

    const matrix_view dense_view = {matrix_buffer, matrix_size, matrix_size};
    const matrix_view padded_view = {matrix_buffer, matrix_size, padded_stride};
    const uint64_t element_count = (uint64_t)matrix_size * matrix_size;
    const uint64_t pass_count = (MIN_READS_PER_MEASUREMENT + element_count - 1u) / element_count;

    double row_first_ns = 0.0;
    double column_first_ns = 0.0;
    double column_padded_ns = 0.0;
    int64_t row_first_checksum = 0;
    int64_t column_first_checksum = 0;
    int64_t padded_checksum = 0;
    int status = 0;

    if (measure_traversal(dense_view, TRAVERSAL_ROW_FIRST, pass_count, &row_first_ns, &row_first_checksum) != 0 ||
        measure_traversal(dense_view, TRAVERSAL_COLUMN_FIRST, pass_count, &column_first_ns,
                          &column_first_checksum) != 0 ||
        measure_traversal(padded_view, TRAVERSAL_COLUMN_FIRST, pass_count, &column_padded_ns,
                          &padded_checksum) != 0) {
        status = -1;
    }
    /* 패딩 보기는 다른 원소 집합을 읽으므로, 같은 보기를 행 순서로 한 번 더해 기준값을 만든다. */
    const int64_t padded_expected_checksum = (status == 0) ? sum_row_first(padded_view) : 0;
    free(matrix_buffer);
    if (status != 0) {
        return -1;
    }

    const int is_checksum_consistent = (row_first_checksum == column_first_checksum) &&
                                       (padded_checksum == padded_expected_checksum);
    printf("%8zu %12.1f %12.3f %14.3f %14.3f %8.2f %8.2f   %s\n",
           matrix_size, (double)(element_count * sizeof(int32_t)) / 1024.0,
           row_first_ns, column_first_ns, column_padded_ns,
           column_first_ns / row_first_ns, column_padded_ns / row_first_ns,
           is_checksum_consistent ? "일치" : "불일치");
    return is_checksum_consistent ? 0 : -1;
}

static int parse_matrix_size(const char *size_text, uint64_t *matrix_size)
{
    if (size_text[0] == '\0' || size_text[0] == '-' || size_text[0] == '+') {
        return -1;
    }
    char *parse_end = NULL;
    errno = 0;
    const unsigned long long candidate = strtoull(size_text, &parse_end, 10);
    if (errno != 0 || parse_end == size_text || *parse_end != '\0' ||
        candidate < MIN_MATRIX_SIZE || candidate > MAX_MATRIX_SIZE) {
        return -1;
    }
    *matrix_size = (uint64_t)candidate;
    return 0;
}

int main(int argc, char *argv[])
{
    uint64_t matrix_sizes[MAX_SIZE_COUNT];
    size_t size_count = 0u;

    if (argc == 1) {
        for (size_t i = 0u; i < sizeof DEFAULT_MATRIX_SIZES / sizeof DEFAULT_MATRIX_SIZES[0]; ++i) {
            matrix_sizes[size_count++] = DEFAULT_MATRIX_SIZES[i];
        }
    } else if ((size_t)(argc - 1) > MAX_SIZE_COUNT) {
        fprintf(stderr, "행렬 크기는 최대 %d개까지 줄 수 있다\n", MAX_SIZE_COUNT);
        return EXIT_FAILURE;
    } else {
        for (int i = 1; i < argc; ++i) {
            if (parse_matrix_size(argv[i], &matrix_sizes[size_count]) != 0) {
                fprintf(stderr, "행렬 크기는 %" PRIu64 "~%" PRIu64 " 정수여야 한다: %s\n",
                        MIN_MATRIX_SIZE, MAX_MATRIX_SIZE, argv[i]);
                return EXIT_FAILURE;
            }
            size_count += 1u;
        }
    }

    printf("int32 정사각 행렬, 측정 1회당 최소 %" PRIu64 "회 읽기, warm-up 1회 + %d회의 median (원소당 ns)\n",
           MIN_READS_PER_MEASUREMENT, REPETITION_COUNT);
    printf("%8s %12s %12s %14s %14s %8s %8s   %s\n", "N", "matrix_KiB", "row_first", "column_first",
           "column_padded", "col/row", "pad/row", "checksum");
    for (size_t i = 0u; i < size_count; ++i) {
        if (compare_orders_for_size((size_t)matrix_sizes[i]) != 0) {
            return EXIT_FAILURE;
        }
        fflush(stdout);
    }
    return EXIT_SUCCESS;
}
