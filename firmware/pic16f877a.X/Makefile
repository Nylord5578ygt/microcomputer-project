GPASM := gpasm
SRC := src/main.asm
BUILD_DIR := build
HEX := $(BUILD_DIR)/main.hex

.PHONY: all clean

all: $(HEX)

$(HEX): $(SRC) | $(BUILD_DIR)
	$(GPASM) -S 2 -o $(HEX) $(SRC)

$(BUILD_DIR):
	mkdir -p $(BUILD_DIR)

clean:
	rm -rf $(BUILD_DIR)
