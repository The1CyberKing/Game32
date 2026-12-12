[← Back to Root README](../README.md)

# Game32 Firmware (`game32_os`)

ESP-IDF / PlatformIO firmware for the **Game32** handheld console (`esp32dev`, 240 MHz, 4 MB flash).

---

## Architecture Overview

`main/main.cpp` splits hardware management and UI rendering across both Xtensa cores using FreeRTOS tasks synchronized with atomic state (`SystemContext` in `include/types.h`) and an I2C bus mutex (`g_i2cMutex`):

| Core | Task | Rate / Pacing | Responsibilities |
| :--- | :--- | :--- | :--- |
| **Core 0** | `core0_system_services_task` (prio 2, 4 KB stack) | `100 ms` loop | `BatteryManager` ADC sampling & `PowerManager` adaptive keepalive load |
| **Core 1** | `core1_graphics_engine_task` (prio 5, 8 KB stack) | `33 ms` (`vTaskDelayUntil`, ~30 FPS) | `InputManager` polling, `StateManager` updates/draws, `DisplayManager` I2C flush |

### Module Breakdown (`firmware/game32_os/lib/`)

- **`DisplayManager`**: Drives the 128×64 **SSD1309** OLED (`0x3C`, SSD1306-compatible command set) over `I2C_NUM_0` (`400 kHz`). Maintains a 1 KB framebuffer (`m_frameBuffer[1024]`), tracks dirty 128-byte display pages (`m_dirtyPages[8]`) to skip unchanged transfers, and tracks lit pixel count (`active_pixel_count`) for `PowerManager`.
- **`PowerManager`**: Monitors `sysContext.active_pixel_count`. When lit pixels drop below `PIXEL_SAFE_THRESHOLD` (`4000`), Core 0 executes a proportional XOR-shift compute loop (`executeAdaptiveKeepalive()`) to prevent the 5 V boost converter from entering auto-shutoff due to ultra-low current draw.
- **`BatteryManager`**: Samples `GPIO 34` (`ADC1_CHANNEL_6`) 30 times (`250 µs` spacing), sorts samples, trims top/bottom 5 outliers, scales across the `100k / 100k` divider, and stores tenths-of-a-percent in `sysContext.battery_percentage_tenths`.
- **`InputManager`**: Polls 8 active-low tactile switches (`UP`, `DOWN`, `LEFT`, `RIGHT`, `A`, `B`, `START`, `SELECT`) with edge detection (`isHeld`, `justPressed`).
- **`AudioEngine`**: Configures ESP32 `LEDC_TIMER_0` / `LEDC_CHANNEL_0` on `GPIO 15`, supporting 2-channel 6 ms time-multiplexing and a 21-step non-linear duty curve (`0`–`20` volume).
- **`SDManager`**: Mounts the FAT32 SD card on `SPI3_HOST` (`MOSI=23`, `MISO=19`, `CLK=18`, `CS=4`) at `/sd` and initializes `/sd/games`, `/sd/games/arduboy`, `/sd/apps`, and `/sd/saves`.
- **`StateMachine`**:
  - `StartupState`: Mounts SD card and shows the 3-second boot splash + battery reading before entering `MenuState`.
  - `MenuState`: Browses `/sd/apps`, `/sd/games/arduboy`, or enters ESP32 light sleep (waking on `BTN_START_GPIO`). Selecting a `.bin` file flashes it to `ota_1` (`esp_ota_begin` / `esp_ota_write` / `esp_ota_end`), updates the boot partition, and calls `esp_restart()`.
  - `OverlayState`: In-game menu triggered by `START + SELECT`, offering Resume, Volume control, and Quit to Menu (commits EEPROM to `/sd/saves/<game>.sav` and reboots back to `ota_0`).
- **`NativeEngine`**: ESP32 compatibility layer for Arduboy2 sketches (`Arduboy2ESP`, `Sprites`, `EEPROM`, `ArduboyTones`, `BeepPin1`/`BeepPin2`, `AVRCompat.h`, `Print.h`), paired with `include/FixedPoints*`.

---

## Configuration Files

- `platformio.ini` — PlatformIO environment (`espressif32`, `espidf`, `-O3`, `4MB` flash, `dout` mode).
- `partitions.csv` — Dual-OTA layout (`ota_0`: `768 KB` OS, `ota_1`: `2944 KB` game slot).
- `include/BoardConfig.h` — Hardware GPIO map and feature flags.
- `include/config.h` — I2C frequency, power keepalive thresholds, ADC filter constants, and task stack sizes.

---

## Build & Format Commands

```bash
# Build firmware
pio run -d firmware/game32_os

# Flash & monitor
pio run -d firmware/game32_os -t upload -t monitor

# Check formatting against root .clang-format
clang-format --dry-run --Werror firmware/game32_os/main/*.cpp firmware/game32_os/lib/*/*.{h,cpp}
```
