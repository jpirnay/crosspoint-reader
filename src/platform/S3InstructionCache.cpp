// ESP32-S3: run the instruction cache at 32 KB instead of the prebuilt core's 16 KB (CROSSPOINT_S3_ICACHE_32KB).
//
// The app sets the size at its start, not the bootloader: call_start_cpu0() passes the size its ESP-IDF was built with
// to a ROM function. An OTA update therefore brings the change, and the core need not be rebuilt (USB MSC needs the
// prebuilt one). Three places know the size:
// - the ROM call: wrapped below (scripts/s3_icache.py adds the --wrap);
// - the linker's memory.ld: the cache's second half is 0x40374000 to 0x40377FFF, where IRAM code starts otherwise. The
//   script links with a copy that starts it at 0x40378000, so internal RAM holds 16 KB less for the heap;
// - the heap's table of memory: compiled for 16 KB, it would hand out that half as free IRAM, since no code is there to
//   reserve it. The reservation below keeps it out of the heap.
// Light sleep asks the chip for the cache's size (sleep_cpu.c), so it needs nothing here.
//
// Remove this, the script and the flag once the core is built with CONFIG_ESP32S3_INSTRUCTION_CACHE_32KB.
#include <sdkconfig.h>

#if CONFIG_IDF_TARGET_ESP32S3 && CROSSPOINT_S3_ICACHE_32KB
#include <esp_attr.h>
#include <heap_memory_layout.h>

#include <cstdint>

#if !CONFIG_ESP32S3_INSTRUCTION_CACHE_16KB
#error "This core sets the instruction cache itself: remove CROSSPOINT_S3_ICACHE_32KB from platformio.ini"
#endif

namespace {
constexpr uint32_t CACHE_BYTES = 0x8000;
}

SOC_RESERVE_MEMORY_REGION(0x40374000, 0x40378000, icache_second_half)

extern "C" {
void __real_rom_config_instruction_cache_mode(uint32_t bytes, uint8_t ways, uint8_t lineBytes);
void __wrap_rom_config_instruction_cache_mode(uint32_t bytes, uint8_t ways, uint8_t lineBytes);
}

// Runs while the cache is being set up: in IRAM, and no data from flash.
void IRAM_ATTR __wrap_rom_config_instruction_cache_mode(uint32_t /*bytes*/, const uint8_t ways,
                                                        const uint8_t lineBytes) {
  __real_rom_config_instruction_cache_mode(CACHE_BYTES, ways, lineBytes);
}
#endif
