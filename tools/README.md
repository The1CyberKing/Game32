[← Back to Root README](../README.md)

# Game32 Batch Compiler Tools

![Batch Compiler Preview](../docs/assets/batch_compiler.png)

## Overview

`batch_compile.py` automates cross-compiling existing 8-bit AVR Arduboy sketches (`.ino` / `.cpp`) into native ESP32 `.bin` images that can be placed directly onto the Game32 SD card (`/sd/games/arduboy`) and flashed into `ota_1` by `MenuState`.

### What `batch_compile.py` Handles

1. **Game Unit Discovery**: Scans `projects/` for standalone `.ino` projects as well as multi-game collections.
2. **AVR-to-ESP32 Source Patching**:
   - Converts legacy Arduino `B010101` binary macros to standard C++14 `0b010101` literals.
   - Strips 16-bit `(uint16_t)` pointer truncations inside `pgm_read_*` calls that fail on 32-bit Xtensa addresses.
   - Renames POSIX-colliding identifiers (such as `mode_t` → `arduboy_mode_t`).
   - Detects custom EEPROM helpers and injects `-DHAS_EEPROM_STUBS` when needed.
3. **PlatformIO Build Generation**: Writes a workspace `platformio.ini` (`espressif32` / `arduino` framework, `2MB` flash image target, `-O3`) and `sdkconfig.defaults` referencing `firmware/game32_os/lib/` and `firmware/game32_os/include/`, then copies resulting `firmware.bin` files to `compiled_games/<GameName>.bin`.

---

## Usage

From a working directory containing a `projects/` folder of Arduboy game sources:

```bash
python3 path/to/Game32/tools/batch_compile.py
```

Compiled binaries are written to `./compiled_games/`.

> **Note**: Game32 OS (`firmware/game32_os`) uses ESP-IDF `espidf` for the launcher and shares its HAL/include headers (`BoardConfig.h`, `NativeEngine`, `FixedPoints`) with standalone Arduino-framework game builds. In the external batch build environment (`ArduboyGamesStripped`), an extended `Arduboy2ESP32` HAL also spawns dedicated FreeRTOS audio tasks (`ArduboyTones`, `ArduboyPlaytune`) and uses `RTC_CNTL_STORE0_REG` crash recovery to return cleanly to `ota_0`.
