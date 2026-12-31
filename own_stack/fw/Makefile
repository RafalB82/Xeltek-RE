# own_stack firmware build (AT91SAM9G20 / ARM926EJ-S, linked @ 0x20000000)
CROSS   ?= arm-none-eabi-
CXX     := $(CROSS)g++
CC      := $(CROSS)gcc
OBJCOPY := $(CROSS)objcopy
OBJDUMP := $(CROSS)objdump
SIZE    := $(CROSS)size

INCLUDES := -I. -Iat91lib/boards/at91sam9g20-ek \
            -Iat91lib/peripherals/pio -Iat91lib/peripherals/usb

COMMONFLAGS := -mcpu=arm926ej-s -marm -mno-thumb-interwork -O2 -g \
               -ffreestanding -fno-exceptions -fno-rtti -fno-unwind-tables \
               -fno-asynchronous-unwind-tables -fno-stack-protector \
               -fno-common -Wall -Wextra -Wno-unused-parameter \
               -fno-builtin -nostdlib $(INCLUDES)

CXXFLAGS := $(COMMONFLAGS) -std=gnu++11
ASFLAGS  := -mcpu=arm926ej-s -marm

SRCS_CPP := main.cpp proto.cpp axelf_data.cpp spi_probe.cpp \
            at91lib/peripherals/pio/pio.cpp \
            at91lib/peripherals/usb/chap_9.cpp \
            at91lib/peripherals/usb/reqcode.cpp \
            at91lib/peripherals/usb/usb_init.cpp
OBJS := startup.o $(SRCS_CPP:.cpp=.o)

# Separate write-capable build for in-circuit DataFlash programming
# (tools/program_bootflash.py --fw own_stack/fw/fw_write.bin).
# Kept out of the default fw.bin so the normal/loaded image stays read-only.
WRITE_BUILD := build_write
WRITE_OBJS := $(addprefix $(WRITE_BUILD)/,$(notdir $(OBJS)))
vpath %.cpp . at91lib/peripherals/pio at91lib/peripherals/usb
vpath %.S .

all: fw.bin fw.elf

startup.o: startup.S
	$(CC) $(ASFLAGS) -c $< -o $@

%.o: %.cpp common.h main.h spi_probe.h
	$(CXX) $(CXXFLAGS) -c $< -o $@

fw.elf: $(OBJS) linker.ld
	$(CXX) $(CXXFLAGS) -T linker.ld -Wl,--build-id=none -Wl,-Map=fw.map -o $@ $(OBJS) -lgcc

fw.bin: fw.elf
	$(OBJCOPY) -O binary $< $@
	$(SIZE) $<
	ls -l $@

$(WRITE_BUILD):
	mkdir -p $(WRITE_BUILD)

$(WRITE_BUILD)/%.o: %.cpp common.h main.h spi_probe.h | $(WRITE_BUILD)
	$(CXX) $(CXXFLAGS) -DSPI_ENABLE_WRITE -c $< -o $@

$(WRITE_BUILD)/%.o: %.S | $(WRITE_BUILD)
	$(CC) $(ASFLAGS) -c $< -o $@

fw_write.elf: $(WRITE_OBJS) linker.ld
	$(CXX) $(CXXFLAGS) -T linker.ld -Wl,--build-id=none -Wl,-Map=$(WRITE_BUILD)/fw_write.map -o $@ $(WRITE_OBJS) -lgcc

fw_write.bin: fw_write.elf
	$(OBJCOPY) -O binary $< $@
	$(SIZE) $<
	ls -l $@

write: fw_write.bin

clean:
	rm -f $(OBJS) fw.elf fw.bin fw.map fw_write.elf fw_write.bin
	rm -rf $(WRITE_BUILD)

.PHONY: all write clean
