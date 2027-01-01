import importlib.util
from pathlib import Path
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "s3_icache.py"
SPEC = importlib.util.spec_from_file_location("s3_icache", SCRIPT)
ICACHE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ICACHE)

# The lines around IRAM in esp32s3/ld/memory.ld of pioarduino 55.03.311.
IRAM = (
    "  iram0_0_seg (RX) : org = (0x40370000 + 0x4000), "
    "len = (((0x403CB700 - (0x40378000 - 0x3FC88000)) - 0x3FC88000) + 0x8000 - 0x4000)\n"
)
OTHER = "  iram0_2_seg (RX) : org = 0x42000020, len = 0x800000-0x20\n"


def length(line):
    return eval(line.split("len = ")[1])


class Environment:
    def __init__(self, mcu="esp32s3", defines=(("CROSSPOINT_S3_ICACHE_32KB", "1"),), **values):
        self.mcu = mcu
        self.values = {"CPPDEFINES": list(defines), **values}

    def BoardConfig(self):
        return {"build.mcu": self.mcu}

    def get(self, name, default=None):
        return self.values.get(name, default)


class MemoryLdTest(unittest.TestCase):
    def test_iram_starts_16kb_later_and_ends_where_it_did(self):
        changed = ICACHE.memory_ld_32kb("MEMORY\n{\n" + IRAM + OTHER + "}\n")
        line = changed.splitlines(keepends=True)[2]
        self.assertIn("org = (0x40370000 + 0x8000),", line)
        self.assertEqual(length(line), length(IRAM) - 0x4000)
        self.assertEqual(changed.replace(line, IRAM), "MEMORY\n{\n" + IRAM + OTHER + "}\n")

    def test_unknown_layouts_are_refused(self):
        for text in (
            OTHER,
            IRAM + IRAM,
            IRAM.replace("+ 0x4000), len", "+ 0x8000), len"),
            IRAM.replace("+ 0x8000 - 0x4000)", "+ 0x8000 - 0x2000)"),
        ):
            self.assertIsNone(ICACHE.memory_ld_32kb(text))


class CheckSymbolsTest(unittest.TestCase):
    def symbols(self, start=0x40378000, wrapper=0x40379000, end=0x40390000):
        return (
            f"{start:08x} A _iram_start\n{end:08x} A _iram_end\n"
            f"{wrapper:08x} T __wrap_rom_config_instruction_cache_mode\n         U elsewhere\n"
            "3c4eb220 d _ZL34reserved_region_icache_second_half\n"
        )

    def test_good_image(self):
        self.assertIsNone(ICACHE.check_symbols(self.symbols()))

    def test_iram_in_the_cache(self):
        self.assertIn("IRAM starts at 0x40374000", ICACHE.check_symbols(self.symbols(start=0x40374000)))

    def test_wrapper_in_flash_or_missing(self):
        self.assertIn("not in IRAM", ICACHE.check_symbols(self.symbols(wrapper=0x42001000)))
        self.assertIn("not in IRAM", ICACHE.check_symbols("40378000 A _iram_start\n40390000 A _iram_end\n"))

    def test_heap_not_told(self):
        without = self.symbols().replace("icache_second_half", "other")
        self.assertIn("heap may hand out", ICACHE.check_symbols(without))


class IsEnabledTest(unittest.TestCase):
    def test_only_s3_application_builds_with_the_flag(self):
        self.assertTrue(ICACHE.is_enabled(Environment()))
        self.assertFalse(ICACHE.is_enabled(Environment(mcu="esp32c3")))
        self.assertFalse(ICACHE.is_enabled(Environment(mcu="esp32s31")))
        self.assertFalse(ICACHE.is_enabled(Environment(defines=())))
        self.assertFalse(ICACHE.is_enabled(Environment(defines=(("CROSSPOINT_S3_ICACHE_32KB", "0"),))))
        self.assertFalse(ICACHE.is_enabled(Environment(ARDUINO_LIB_COMPILE_FLAG="Build")))


if __name__ == "__main__":
    unittest.main()
