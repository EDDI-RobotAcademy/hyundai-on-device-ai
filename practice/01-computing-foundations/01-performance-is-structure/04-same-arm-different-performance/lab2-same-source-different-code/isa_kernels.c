/*
 * Lab 2: 같은 C 코드, 다른 기계어 (본문 02, 07, 14절).
 *
 * 두 함수는 어떤 ARMv8 코어에서도 의미가 같다. 하지만 컴파일러가 쓸 수 있는 명령은 대상 ISA 버전에 따라 다르다.
 *   dot_product_int8          : ARMv8.2 dot product 확장(asimddp)이 있으면 sdot 명령 하나로 4쌍을 곱해 더한다.
 *   increment_counter_repeatedly: ARMv8.1 LSE(atomics)가 있으면 ldadd 한 명령, 없으면 ldxr/stxr 재시도 루프다.
 * 이 파일은 운영체제 라이브러리를 쓰지 않으므로 어느 PC에서든 AArch64 어셈블리로 바꿔 볼 수 있다.
 */
#include "isa_kernels.h"

int32_t dot_product_int8(const int8_t *left, const int8_t *right, size_t element_count)
{
    int32_t running_total = 0;
    for (size_t i = 0u; i < element_count; ++i) {
        running_total += (int32_t)left[i] * (int32_t)right[i];
    }
    return running_total;
}

uint64_t increment_counter_repeatedly(_Atomic uint64_t *counter, uint64_t increment_count)
{
    uint64_t latest_value = 0u;
    for (uint64_t i = 0u; i < increment_count; ++i) {
        latest_value = atomic_fetch_add_explicit(counter, 1u, memory_order_relaxed) + 1u;
    }
    return latest_value;
}

/* ACLE(Arm C Language Extensions) 매크로: 컴파일러가 해당 기능을 써도 된다고 판단했을 때 정의된다. */
const char *describe_build_target(void)
{
#if defined(__aarch64__)
#if defined(__ARM_FEATURE_DOTPROD) && defined(__ARM_FEATURE_ATOMICS)
    return "AArch64, LSE atomics 사용, dot product 사용";
#elif defined(__ARM_FEATURE_ATOMICS)
    return "AArch64, LSE atomics 사용, dot product 미사용";
#elif defined(__ARM_FEATURE_DOTPROD)
    return "AArch64, LSE atomics 미사용, dot product 사용";
#else
    return "AArch64 기본(ARMv8.0): LSE atomics 미사용, dot product 미사용";
#endif
#elif defined(__x86_64__)
#if defined(__AVX2__)
    return "x86-64, AVX2 사용";
#else
    return "x86-64 기본(SSE2까지)";
#endif
#else
    return "기타 ISA";
#endif
}
