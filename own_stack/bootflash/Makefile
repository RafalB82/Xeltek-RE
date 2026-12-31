# SP611S standalone boot flash image for AT45DB161E (528 B pages).
#
# Stage 1  : linked @ 0x00000000 (internal SRAM0 after ROM remap), loaded by the
#            AT91SAM9G20 boot ROM from DataFlash offset 0x0000 (size in vector 6).
# Stage 2  : our own_stack firmware linked @ 0x20000000 (SDRAM), compiled with
#            -DBOOTFLASH_STANDALONE so it initializes SMC/ISP1582 itself instead
#            of inheriting D14 state from loader.bin.
# Final BIN: 2,162,688 B (4096 x 528 B), built by tools/build_bootflash.py.

CROSS   ?= arm-none-eabi-
CC      := $(CROSS)gcc
CXX     := $(CROSS)g++
OBJCOPY := $(CROSS)objcopy
SIZE    := $(CROSS)size
PYTHON  ?= python3

INCLUDES := -I../fw -I../fw/at91lib/boards/at91sam9g20-ek \
            -I../fw/at91lib/peripherals/pio -I../fw/at91lib/peripherals/usb

COMMONFLAGS := -mcpu=arm926ej-s -marm -mno-thumb-interwork -O2 -g \
               -ffreestanding -fno-exceptions -fno-rtti -fno-unwind-tables \
               -fno-asynchronous-unwind-tables -fno-stack-protector \
               -fno-common -Wall -Wextra -Wno-unused-parameter \
               -fno-builtin -nostdlib $(INCLUDES)

CXXFLAGS := $(COMMONFLAGS) -std=gnu++11
ASFLAGS  := -mcpu=arm926ej-s -marm

STAGE2_SRCS := ../fw/startup.S ../fw/main.cpp ../fw/proto.cpp \
               ../fw/axelf_data.cpp ../fw/spi_probe.cpp \
               ../fw/at91lib/peripherals/pio/pio.cpp \
               ../fw/at91lib/peripherals/usb/chap_9.cpp \
               ../fw/at91lib/peripherals/usb/reqcode.cpp \
               ../fw/at91lib/peripherals/usb/usb_init.cpp
STAGE2_OBJS := $(addprefix build/,$(notdir $(patsubst %.cpp,%.o,$(patsubst %.S,%.o,$(STAGE2_SRCS)))))

vpath %.cpp ../fw ../fw/at91lib/peripherals/pio ../fw/at91lib/peripherals/usb
vpath %.S   ../fw

all: build/stage1.bin build/stage2.bin ../../out/own_bootflash/SP611S_OWN_BOOTFLASH_528.BIN

build:
	mkdir -p build

# SPI_ENABLE_WRITE adds cmd 0x30 subcmd 2 (in-circuit AT45DB161E page program) so
# that once a standalone image boots with working USB, subsequent bootflash
# iterations can be programmed in-circuit over USB (program_bootflash.py --force)
# instead of desoldering U8 for a T48 reflash.
build/%.o: %.cpp ../fw/common.h ../fw/main.h | build
	$(CXX) $(CXXFLAGS) -DBOOTFLASH_STANDALONE -DSPI_ENABLE_WRITE -c $< -o $@

build/%.o: %.S | build
	$(CC) $(ASFLAGS) -c $< -o $@

build/stage2.elf: $(STAGE2_OBJS) ../fw/linker.ld
	$(CXX) $(CXXFLAGS) -T ../fw/linker.ld -Wl,--build-id=none -Wl,-Map=build/stage2.map -o $@ $(STAGE2_OBJS) -lgcc
	$(SIZE) $@

build/stage2.bin: build/stage2.elf
	$(OBJCOPY) -O binary $< $@

build/stage1_vectors.o: stage1_vectors.S | build
	$(CC) $(ASFLAGS) -c $< -o $@

# STAGE2_SIZE is expanded when this recipe runs, i.e. after build/stage2.bin exists.
build/stage1.bin: stage1.cpp stage1_vectors.S stage1.ld build/stage1_vectors.o ../fw/common.h build/stage2.bin
	$(CXX) $(CXXFLAGS) -DSTAGE2_SIZE=$(shell stat -c%s build/stage2.bin) -c stage1.cpp -o build/stage1.o
	$(CXX) $(CXXFLAGS) -T stage1.ld -Wl,--build-id=none -Wl,-Map=build/stage1.map -o build/stage1.elf build/stage1_vectors.o build/stage1.o -lgcc
	$(SIZE) build/stage1.elf
	$(OBJCOPY) -O binary build/stage1.elf $@
	$(PYTHON) -c "import pathlib; p=pathlib.Path('$@'); d=bytearray(p.read_bytes()); assert len(d)<16384; d[0x14:0x18]=len(d).to_bytes(4,'little'); p.write_bytes(d); print('stage1.bin:', len(d), 'bytes, vector6=', len(d))"

../../out/own_bootflash/SP611S_OWN_BOOTFLASH_528.BIN: build/stage1.bin build/stage2.bin ../../tools/build_bootflash.py
	mkdir -p $(dir $@)
	$(PYTHON) ../../tools/build_bootflash.py --stage1 build/stage1.bin --stage2 build/stage2.bin --out $@

clean:
	rm -rf build ../../out/own_bootflash/SP611S_OWN_BOOTFLASH_528.BIN

.PHONY: all clean
