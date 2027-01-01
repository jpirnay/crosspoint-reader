"""Link the ESP32-S3 firmware for a 32 KB instruction cache (CROSSPOINT_S3_ICACHE_32KB).

src/platform/S3InstructionCache.cpp explains what the cache size touches. This is the link side:

- ``-T memory.ld`` becomes a copy of the core's own file, written to the build folder, whose IRAM
  starts after a 32 KB cache instead of a 16 KB one. The core's package is not changed. Where IRAM
  starts and the cache's share of its length must read as we know them, or the build stops.
- The app's call of the ROM function that sets the cache goes to our wrapper.
- The linked ELF is checked: IRAM starts at 0x40378000, the wrapper is in it, and the heap's table
  reserves the cache's second half. Neither code nor the heap may use that half.

Does nothing on other chips or without the flag. It is a post: script because the framework's
builder writes LINKFLAGS after the pre: scripts have run.
"""
import re
import subprocess
from pathlib import Path

IRAM_16KB = "iram0_0_seg (RX) : org = (0x40370000 + 0x4000), len = "
LENGTH_16KB = "+ 0x8000 - 0x4000)"
IRAM_START = 0x40378000
WRAPPED = "rom_config_instruction_cache_mode"
RESERVED = "reserved_region_icache_second_half"


def memory_ld_32kb(text):
    """The core's memory.ld with IRAM behind a 32 KB cache, or None if its IRAM line is not the known one."""
    lines = text.splitlines(keepends=True)
    hits = [i for i, line in enumerate(lines) if line.strip().startswith(IRAM_16KB)]
    if len(hits) != 1 or lines[hits[0]].count(LENGTH_16KB) != 1:
        return None
    line = lines[hits[0]]
    lines[hits[0]] = line.replace("+ 0x4000), len", "+ 0x8000), len").replace(LENGTH_16KB, "+ 0x8000 - 0x8000)")
    return "".join(lines)


def check_symbols(nm_output):
    """What is wrong with the linked image, or None."""
    address = {}
    for line in nm_output.splitlines():
        match = re.match(r"([0-9a-f]+) \w (\S+)$", line)
        if match:
            address[match.group(2)] = int(match.group(1), 16)
    if address.get("_iram_start") != IRAM_START:
        return f"IRAM starts at {address.get('_iram_start', 0):#x}, not {IRAM_START:#x}"
    wrapper = address.get("__wrap_" + WRAPPED, 0)
    if not IRAM_START <= wrapper < address.get("_iram_end", 0):
        return f"the wrapper of {WRAPPED} is not in IRAM ({wrapper:#x})"
    if not any(name.endswith(RESERVED) for name in address):  # a C++ static: the name is mangled
        return "the heap may hand out the cache's second half (no " + RESERVED + ")"
    return None


def is_enabled(env):
    if env.BoardConfig().get("build.mcu") != "esp32s3":
        return False
    # The outer core-generation pass of a custom_sdkconfig build links no application.
    if env.get("ARDUINO_LIB_COMPILE_FLAG") == "Build":
        return False
    defines = {}
    for define in env.get("CPPDEFINES", []):
        name, value = (define[0], define[1]) if isinstance(define, (tuple, list)) and len(define) > 1 else (define, 1)
        defines[str(name)] = str(value)
    return defines.get("CROSSPOINT_S3_ICACHE_32KB", "0") != "0"


def configure_icache(env):
    libs = Path(env.PioPlatform().get_package_dir("framework-arduinoespressif32-libs"))
    original = libs / "esp32s3" / "ld" / "memory.ld"
    text = memory_ld_32kb(original.read_text(encoding="utf-8"))
    if text is None:
        raise RuntimeError(f"{original} does not hold the IRAM line that s3_icache.py knows")

    flags = list(env["LINKFLAGS"])
    at = [i + 1 for i in range(len(flags) - 1) if flags[i] == "-T" and flags[i + 1] == "memory.ld"]
    if len(at) != 1:
        raise RuntimeError(f"Expected one `-T memory.ld` in LINKFLAGS, found {len(at)}")

    ours = Path(env.subst("$BUILD_DIR")) / "memory_icache32k.ld"
    ours.parent.mkdir(parents=True, exist_ok=True)
    if not ours.exists() or ours.read_text(encoding="utf-8") != text:
        ours.write_text(text, encoding="utf-8", newline="\n")
    flags[at[0]] = str(ours)
    env.Replace(LINKFLAGS=flags + ["-Wl,--wrap=" + WRAPPED])
    env.Depends("$BUILD_DIR/${PROGNAME}.elf", str(ours))

    compiler = Path(env.WhereIs(env.subst("$CC")))
    nm = compiler.with_name(compiler.name.replace("gcc", "nm"))

    def check_elf(target, source, env):
        symbols = subprocess.run([str(nm), target[0].get_abspath()], check=True, capture_output=True, text=True).stdout
        wrong = check_symbols(symbols)
        if wrong:
            print(f"s3_icache: ERROR: {wrong}")
            return 1
        print(f"s3_icache: 32 KB instruction cache, IRAM from {IRAM_START:#x}")
        return 0

    env.AddPostAction("$BUILD_DIR/${PROGNAME}.elf", env.VerboseAction(check_elf, "Checking the 32 KB cache's layout"))


try:
    Import("env")  # noqa: F821 -- provided by PlatformIO
except NameError:
    pass
else:
    if is_enabled(env):  # noqa: F821
        configure_icache(env)  # noqa: F821
