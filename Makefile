CC ?= cc
PYTHON ?= python3
BUILD ?= build
CFLAGS ?= -O2
WARN = -std=c11 -Wall -Wextra -Wpedantic -Werror
.PHONY: all test asan bench clean
all: $(BUILD)/orbisstats
$(BUILD)/orbisstats: src/main.c src/sampler.c src/sampler.h src/event.h Makefile
	mkdir -p $(BUILD)
	$(CC) $(WARN) $(CFLAGS) src/main.c src/sampler.c $(LDFLAGS) -o $@
test: all
	$(PYTHON) tests/check.py $(BUILD)/orbisstats --sampler $(BUILD)/sampler_fixture
asan:
	$(MAKE) BUILD=build-asan CFLAGS="-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer" LDFLAGS="$(SAN_LDFLAGS)" test
bench: all
	$(PYTHON) tests/check.py $(BUILD)/orbisstats --bench
clean:
	rm -rf build build-asan
.PHONY: mutation
mutation:
	CC="$(CC)" $(PYTHON) tests/mutation.py
$(BUILD)/sampler_fixture: src/sampler.c src/sampler.h src/event.h tests/sampler_fixture.c Makefile
	mkdir -p $(BUILD)
	$(CC) $(WARN) $(CFLAGS) -Isrc src/sampler.c tests/sampler_fixture.c $(LDFLAGS) -o $@
test: $(BUILD)/sampler_fixture

# Type-check two public declarations only. Produces a relocatable object, not
# a payload. Both symbols must remain unresolved; no SDK libraries are linked.
PS4_CLANG ?= clang
PS4_LLVM_NM ?= llvm-nm
.PHONY: ps4-header-probe
ps4-header-probe:
	test -f "$(OO_PS4_TOOLCHAIN)/include/orbis/SystemService.h"
	test -f "$(OO_PS4_TOOLCHAIN)/include/orbis/UserService.h"
	mkdir -p $(BUILD)
	"$(PS4_CLANG)" --target=x86_64-unknown-freebsd12 -ffreestanding $(WARN) \
	    -isystem "$(OO_PS4_TOOLCHAIN)/include" -c tools/foreground_header_probe.c \
	    -o "$(BUILD)/foreground_header_probe.o"
	"$(PS4_LLVM_NM)" -u "$(BUILD)/foreground_header_probe.o"
	@test "$$("$(PS4_LLVM_NM)" -u -j "$(BUILD)/foreground_header_probe.o")" = \
	    "$$(printf '%s\n' sceSystemServiceGetAppIdOfBigApp sceUserServiceGetForegroundUser)"
