HOST_CC ?= clang
PYTHON ?= python3
BUILD_DIR := build
PS4_PAYLOAD_SDK ?=

.PHONY: test asan payload clean

test:
	$(PYTHON) -m unittest discover -s tests -v
	mkdir -p $(BUILD_DIR)
	$(HOST_CC) -std=c11 -O2 -Wall -Wextra -Werror -Inative tests/test_foreground.c native/foreground.c -o $(BUILD_DIR)/test_foreground
	$(BUILD_DIR)/test_foreground

asan:
	mkdir -p $(BUILD_DIR)
	$(HOST_CC) -std=c11 -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-omit-frame-pointer -Inative tests/test_foreground.c native/foreground.c -o $(BUILD_DIR)/test_foreground_asan
	$(BUILD_DIR)/test_foreground_asan

payload:
	@test -x "$(PS4_PAYLOAD_SDK)/bin/orbis-clang" || (echo "Set PS4_PAYLOAD_SDK to a built ps4-payload-sdk checkout"; exit 1)
	mkdir -p $(BUILD_DIR)
	$(PS4_PAYLOAD_SDK)/bin/orbis-clang -D__PS4__ -O2 -Wall -Wextra -Werror -Inative -o $(BUILD_DIR)/orbisStats.elf native/sampler.c native/foreground.c -lSceSystemService -lSceUserService

clean:
	rm -rf $(BUILD_DIR)
