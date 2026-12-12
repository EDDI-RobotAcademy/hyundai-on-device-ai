# Lab 2 빌드. 컴파일러는 make 기본값 cc를 쓴다. 바꾸려면: make CC=clang
#
#   isa_features_baseline : 컴파일러 기본 ISA 수준
#   isa_features_extended : AArch64 -> ARMv8.2 + dot product, x86-64 -> 이 PC의 모든 확장(-march=native)
#   make assembly         : 두 수준으로 isa_kernels.c를 어셈블리로 (이 장비 ISA)
#   make assembly-cross   : Clang으로 Cortex-A72용, Cortex-A78AE용 AArch64 어셈블리 (어느 PC에서나)
#
# 두 실행 파일은 -march만 다르고 나머지 옵션은 같다.
# -O3: GCC는 -O2에서 내적 반복문을 SIMD로 바꾸지 않을 수 있어, 확장 명령이 쓰이는지 비교하려고 -O3를 쓴다.

CFLAGS ?= -std=c11 -O3 -Wall -Wextra -Wpedantic -Wconversion
CROSS_CLANG ?= clang

TARGET_MACHINE := $(shell $(CC) -dumpmachine)
ifneq (,$(findstring aarch64,$(TARGET_MACHINE)))
EXTENDED_FLAGS := -march=armv8.2-a+dotprod
else ifneq (,$(findstring x86_64,$(TARGET_MACHINE)))
EXTENDED_FLAGS := -march=native
else
EXTENDED_FLAGS :=
endif

SOURCES := isa_features.c isa_kernels.c
CROSS_CORES := cortex-a72 cortex-a78ae

.PHONY: all assembly assembly-cross clean

all: isa_features_baseline isa_features_extended

isa_features_baseline: $(SOURCES) isa_kernels.h
	$(CC) $(CFLAGS) $(SOURCES) -o $@

isa_features_extended: $(SOURCES) isa_kernels.h
	$(CC) $(CFLAGS) $(EXTENDED_FLAGS) $(SOURCES) -o $@

assembly: isa_kernels.c isa_kernels.h
	$(CC) $(CFLAGS) -S isa_kernels.c -o kernels_baseline.s
	$(CC) $(CFLAGS) $(EXTENDED_FLAGS) -S isa_kernels.c -o kernels_extended.s

assembly-cross: isa_kernels.c isa_kernels.h
	$(foreach core,$(CROSS_CORES),$(CROSS_CLANG) --target=aarch64-linux-gnu -mcpu=$(core) $(CFLAGS) -S isa_kernels.c -o kernels_$(core).s &&) true

clean:
	rm -f isa_features_baseline isa_features_extended kernels_*.s
