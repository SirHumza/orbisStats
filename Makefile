CC ?= cc
PYTHON ?= python3
BUILD ?= build
CFLAGS ?= -O2
WARN = -std=c11 -Wall -Wextra -Wpedantic -Werror
.PHONY: all test asan bench clean
all: $(BUILD)/orbisstats
$(BUILD)/orbisstats: src/main.c Makefile
	mkdir -p $(BUILD)
	$(CC) $(WARN) $(CFLAGS) $< $(LDFLAGS) -o $@
test: all
	$(PYTHON) tests/check.py $(BUILD)/orbisstats
asan:
	$(MAKE) BUILD=build-asan CFLAGS="-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer" LDFLAGS="$(SAN_LDFLAGS)" test
bench: all
	$(PYTHON) tests/check.py $(BUILD)/orbisstats --bench
clean:
	rm -rf build build-asan
.PHONY: mutation
mutation:
	CC="$(CC)" $(PYTHON) tests/mutation.py
