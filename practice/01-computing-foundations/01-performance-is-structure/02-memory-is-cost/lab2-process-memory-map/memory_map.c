/*
 * Lab 2: 프로세스의 가상 주소 공간 지도 그리기.
 *
 * 코드, 읽기 전용 데이터, Data, BSS, Heap, Stack에 놓인 대상의 주소를 모아
 * 높은 주소부터 정렬해 출력한다. 이어서 운영체제가 보는 이 프로세스의 메모리 영역 목록을 출력한다.
 *   Linux  : /proc/self/maps 내용을 그대로 출력한다.
 *   Windows: VirtualQuery로 사용 중(committed)인 영역을 훑어 같은 역할의 목록을 만든다.
 *
 * 사용법:
 *   memory_map              주소 지도 출력
 *   memory_map --tag 111    같은 전역 변수에 111을 쓰고 Enter를 누를 때까지 기다린다.
 *                           두 터미널에서 다른 tag로 동시에 실행해 "같은 주소, 다른 값"을 확인한다.
 *
 * 함수 호출 구조(main -> calculate -> add)를 그대로 보기 위해 Makefile은 -O0으로 빌드한다.
 */
#include <errno.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#endif

enum {
    SMALL_HEAP_BLOCK_BYTES = 64,
    LARGE_HEAP_BLOCK_BYTES = 4 * 1024 * 1024,
    MAX_MAP_ENTRY_COUNT = 16,
    MAPS_LINE_CAPACITY = 512
};

static const char READ_ONLY_MESSAGE[] = "read-only message"; /* .rodata */
static int32_t initialized_global_counter = 42;             /* .data: 0이 아닌 초기값 */
static int32_t zero_initialized_global_counter;              /* .bss: 0으로 시작 */

typedef struct {
    const char *region_name;
    const char *object_description;
    uintptr_t address;
} memory_map_entry;

typedef struct {
    memory_map_entry entries[MAX_MAP_ENTRY_COUNT];
    size_t entry_count;
} memory_map;

typedef struct {
    uintptr_t main_local_address;
    uintptr_t calculate_local_address;
    uintptr_t add_local_address;
} call_frame_addresses;

/* 용량을 넘으면 기록하지 않고 -1을 반환한다. */
static int record_entry(memory_map *map, const char *region_name,
                        const char *object_description, uintptr_t address)
{
    if (map->entry_count >= MAX_MAP_ENTRY_COUNT) {
        return -1;
    }
    map->entries[map->entry_count] = (memory_map_entry){region_name, object_description, address};
    map->entry_count += 1u;
    return 0;
}

/* 본문 05절 예제와 같은 호출 구조. volatile 지역 변수의 주소를 기록해 각 호출의 Stack 위치를 본다. */
static int32_t add(int32_t first_operand, int32_t second_operand, call_frame_addresses *frames)
{
    volatile int32_t add_local = first_operand;
    frames->add_local_address = (uintptr_t)&add_local;
    return add_local + second_operand;
}

static int32_t calculate(call_frame_addresses *frames)
{
    volatile int32_t calculate_local = 0;
    frames->calculate_local_address = (uintptr_t)&calculate_local;
    return add(3, 5, frames) + calculate_local;
}

static int compare_address_descending(const void *left_pointer, const void *right_pointer)
{
    const uintptr_t left_address = ((const memory_map_entry *)left_pointer)->address;
    const uintptr_t right_address = ((const memory_map_entry *)right_pointer)->address;
    return (left_address < right_address) - (left_address > right_address);
}

static void print_memory_map(memory_map *map)
{
    qsort(map->entries, map->entry_count, sizeof map->entries[0], compare_address_descending);
    printf("%-20s %-8s %-36s %s\n", "address", "region", "object", "gap to next lower");
    for (size_t i = 0u; i < map->entry_count; ++i) {
        const memory_map_entry *entry = &map->entries[i];
        printf("0x%016" PRIxPTR "   %-8s %-36s", entry->address, entry->region_name,
               entry->object_description);
        if (i + 1u < map->entry_count) {
            const uintptr_t gap_bytes = entry->address - map->entries[i + 1u].address;
            printf(" %" PRIuPTR " bytes", gap_bytes);
        }
        printf("\n");
    }
}

static void print_stack_frames(const call_frame_addresses *frames)
{
    printf("\n[Stack] main -> calculate -> add 호출 시 지역 변수 주소\n");
    printf("  main      : 0x%016" PRIxPTR "\n", frames->main_local_address);
    printf("  calculate : 0x%016" PRIxPTR "\n", frames->calculate_local_address);
    printf("  add       : 0x%016" PRIxPTR "\n", frames->add_local_address);
    if (frames->add_local_address < frames->calculate_local_address &&
        frames->calculate_local_address < frames->main_local_address) {
        printf("  -> 호출이 깊어질수록 주소가 낮아진다: 이 시스템의 Stack은 낮은 주소 방향으로 자란다\n");
    } else {
        printf("  -> 주소가 단순히 감소하지 않는다. 빌드 옵션(-O0 여부)과 인라인 여부를 확인한다\n");
    }
}

#ifdef _WIN32
/* 페이지 보호 속성을 /proc/self/maps와 비슷한 r/w/x 표기로 바꾼다. 끝의 c는 copy-on-write(쓰는 순간 복사)다. */
static const char *describe_page_protection(DWORD protection)
{
    switch (protection & 0xFFu) { /* 하위 8비트가 기본 보호 속성, 나머지는 GUARD 등 수식어다 */
    case PAGE_NOACCESS: return "---";
    case PAGE_READONLY: return "r--";
    case PAGE_READWRITE: return "rw-";
    case PAGE_WRITECOPY: return "rw-c";
    case PAGE_EXECUTE: return "--x";
    case PAGE_EXECUTE_READ: return "r-x";
    case PAGE_EXECUTE_READWRITE: return "rwx";
    case PAGE_EXECUTE_WRITECOPY: return "rwxc";
    default: return "?";
    }
}

static const char *describe_region_kind(DWORD region_kind)
{
    switch (region_kind) {
    case MEM_IMAGE: return "image";    /* 실행 파일·DLL을 올린 영역 */
    case MEM_MAPPED: return "mapped";  /* 파일 매핑 */
    case MEM_PRIVATE: return "private"; /* 이 프로세스 전용: Heap, Stack 등 */
    default: return "?";
    }
}

/* image 영역이면 어느 실행 파일·DLL인지 파일 이름만 적는다. 알 수 없으면 빈 문자열. */
static void write_module_name(const MEMORY_BASIC_INFORMATION *region, char *module_name, size_t capacity)
{
    module_name[0] = '\0';
    if (region->Type != MEM_IMAGE || capacity > MAXDWORD) {
        return;
    }
    char module_path[MAX_PATH];
    const DWORD path_length = GetModuleFileNameA((HMODULE)region->AllocationBase, module_path, MAX_PATH);
    if (path_length == 0u || path_length >= MAX_PATH) {
        return;
    }
    const char *file_name = strrchr(module_path, '\\');
    file_name = (file_name == NULL) ? module_path : file_name + 1;
    snprintf(module_name, capacity, "%s", file_name);
}

/* Windows: 사용 중(committed)인 영역마다 주소 범위, 보호 속성, 종류, 그 안에 있는 지도 대상을 출력한다. */
static void print_kernel_mappings(const memory_map *map)
{
    printf("\n[Windows VirtualQuery] 사용 중(committed)인 영역: 주소 범위  크기  권한  guard  종류  모듈 / 이 영역에 있는 지도 대상\n");
    uintptr_t query_address = 0u;
    MEMORY_BASIC_INFORMATION region;
    while (VirtualQuery((const void *)query_address, &region, sizeof region) == sizeof region) {
        const uintptr_t region_start = (uintptr_t)region.BaseAddress;
        const uintptr_t region_end = region_start + region.RegionSize;
        if (region_end <= region_start) {
            break; /* 주소 공간 끝에서 넘침 방지 */
        }
        if (region.State == MEM_COMMIT) {
            char module_name[MAX_PATH];
            write_module_name(&region, module_name, sizeof module_name);
            printf("%016" PRIxPTR "-%016" PRIxPTR " %8" PRIuPTR " KiB  %-4s  %-5s  %-7s  %s",
                   region_start, region_end, (uintptr_t)(region.RegionSize / 1024u),
                   describe_page_protection(region.Protect), (region.Protect & PAGE_GUARD) ? "guard" : "",
                   describe_region_kind(region.Type), module_name);
            for (size_t i = 0u; i < map->entry_count; ++i) {
                const uintptr_t object_address = map->entries[i].address;
                if (object_address >= region_start && object_address < region_end) {
                    printf(" <- %s", map->entries[i].object_description);
                }
            }
            printf("\n");
        }
        query_address = region_end;
    }
}
#else
/* Linux 전용: 커널이 보는 이 프로세스의 매핑 목록. 다른 OS에서는 안내만 출력한다. */
static void print_kernel_mappings(const memory_map *map)
{
    (void)map; /* /proc/self/maps가 주소 범위를 직접 보여 주므로 지도 대상 표시는 학생이 찾는다 */
    FILE *maps_file = fopen("/proc/self/maps", "r");
    if (maps_file == NULL) {
        printf("\n[/proc/self/maps] 열 수 없다 (%s). Linux가 아니면 정상이다.\n", strerror(errno));
        return;
    }
    printf("\n[/proc/self/maps] 주소 범위  권한  오프셋  장치  inode  매핑 대상\n");
    char maps_line[MAPS_LINE_CAPACITY];
    while (fgets(maps_line, sizeof maps_line, maps_file) != NULL) {
        fputs(maps_line, stdout);
    }
    if (ferror(maps_file)) {
        printf("(읽는 중 오류 발생, 출력이 불완전할 수 있다)\n");
    }
    fclose(maps_file);
}
#endif

/* 성공 시 0, 숫자가 아니거나 int32_t 범위를 벗어나면 -1. 실패 시 *parsed_tag는 바꾸지 않는다. */
static int parse_tag(const char *tag_text, int32_t *parsed_tag)
{
    char *parse_end = NULL;
    errno = 0;
    const long candidate = strtol(tag_text, &parse_end, 10);
    if (errno != 0 || parse_end == tag_text || *parse_end != '\0' ||
        candidate < INT32_MIN || candidate > INT32_MAX) {
        return -1;
    }
    *parsed_tag = (int32_t)candidate;
    return 0;
}

static int run_shared_address_experiment(int32_t tag)
{
    initialized_global_counter = tag;
    printf("initialized_global_counter 주소 = %p, 값 = %" PRId32 "\n",
           (void *)&initialized_global_counter, initialized_global_counter);
    printf("다른 터미널에서 다른 tag로 실행한 뒤, 두 출력을 비교하고 Enter를 누른다...\n");
    fflush(stdout);
    (void)getchar();
    printf("종료 직전 값 = %" PRId32 " (다른 프로세스가 같은 주소에 써도 바뀌지 않았는가?)\n",
           initialized_global_counter);
    return EXIT_SUCCESS;
}

int main(int argc, char *argv[])
{
    if (argc == 3 && strcmp(argv[1], "--tag") == 0) {
        int32_t tag = 0;
        if (parse_tag(argv[2], &tag) != 0) {
            fprintf(stderr, "tag는 int32_t 범위의 정수여야 한다: %s\n", argv[2]);
            return EXIT_FAILURE;
        }
        return run_shared_address_experiment(tag);
    }
    if (argc != 1) {
        fprintf(stderr, "사용법: %s [--tag 정수]\n", argv[0]);
        return EXIT_FAILURE;
    }

    unsigned char *small_heap_block = malloc(SMALL_HEAP_BLOCK_BYTES);
    unsigned char *large_heap_block = malloc(LARGE_HEAP_BLOCK_BYTES);
    if (small_heap_block == NULL || large_heap_block == NULL) {
        fprintf(stderr, "Heap 할당 실패\n");
        free(small_heap_block);
        free(large_heap_block);
        return EXIT_FAILURE;
    }
    small_heap_block[0] = 1u;
    large_heap_block[0] = 1u;

    call_frame_addresses frames = {0u, 0u, 0u};
    volatile int32_t main_local = 0;
    frames.main_local_address = (uintptr_t)&main_local;
    const int32_t operand_sum = calculate(&frames);

    memory_map map = {.entry_count = 0u};
    int record_status = 0;
    record_status |= record_entry(&map, "Code", "function main", (uintptr_t)&main);
    record_status |= record_entry(&map, "Code", "function add", (uintptr_t)&add);
    record_status |= record_entry(&map, "RoData", "READ_ONLY_MESSAGE", (uintptr_t)READ_ONLY_MESSAGE);
    record_status |= record_entry(&map, "Data", "initialized_global_counter",
                                  (uintptr_t)&initialized_global_counter);
    record_status |= record_entry(&map, "BSS", "zero_initialized_global_counter",
                                  (uintptr_t)&zero_initialized_global_counter);
    record_status |= record_entry(&map, "Heap", "malloc(64 bytes)", (uintptr_t)small_heap_block);
    record_status |= record_entry(&map, "Heap", "malloc(4 MiB)", (uintptr_t)large_heap_block);
    record_status |= record_entry(&map, "Stack", "main_local", frames.main_local_address);
    record_status |= record_entry(&map, "Stack", "add_local", frames.add_local_address);
    if (record_status != 0) {
        fprintf(stderr, "지도 항목이 용량(%d)을 넘었다\n", MAX_MAP_ENTRY_COUNT);
        free(small_heap_block);
        free(large_heap_block);
        return EXIT_FAILURE;
    }

    printf("add(3, 5) = %" PRId32 "\n\n", operand_sum);
    print_memory_map(&map);
    print_stack_frames(&frames);
    print_kernel_mappings(&map);

    free(small_heap_block);
    free(large_heap_block);
    return EXIT_SUCCESS;
}
