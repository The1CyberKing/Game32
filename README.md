# Game32 — Custom ESP32 Handheld Gaming Console

A custom-designed retro handheld console built on a **dual-core Xtensa ESP32 (`ESP32-WROOM-32`)**, featuring a custom 2-layer KiCad carrier PCB, a 3D-printed enclosure modeled in Onshape, and an ESP-IDF / FreeRTOS operating system (`Game32 OS`) that launches compiled Arduboy games natively from an SD card via dual-partition OTA flashing.

> Looking for the full build log and narrative write-up? See the [Personal-Projects Showcase](https://github.com/The1CyberKing/Personal-Projects).

![Game32 Handheld](docs/assets/hero_shot.jpeg)

---

## Key Highlights

- **Dual-Partition OTA Game Launcher**: Instead of slow software AVR-8 emulation (~7 FPS), `Game32 OS` lives in `ota_0` (`768 KB`), streams pre-compiled ESP32 game binaries (`.bin`) from the SD card into `ota_1` (`2944 KB`), and reboots natively into each game.
- **Dual-Core FreeRTOS Scheduling**:
  - **Core 0**: Battery ADC voltage monitoring (`BatteryManager`) and an adaptive CPU keepalive load (`PowerManager`) that prevents the 5 V boost converter from shutting down during low-draw frames.
  - **Core 1**: ~30 FPS launcher loop (`InputManager`, `StateManager`, and dirty-page I2C `DisplayManager` updates protected by `g_i2cMutex`).
- **Arduboy Compatibility Layer**: `NativeEngine` + `tools/batch_compile.py` wrap Arduboy2 graphics, sprites, input, EEPROM-to-SD `.sav` persistence, and LEDC PWM audio APIs for native 32-bit execution.
- **Full Custom Hardware**: 2-layer KiCad carrier board with custom devkit/power footprints, split power vias, dual ground pours, and a 3D-printed shell with Xbox-inspired button geometry.

---

## System Architecture

```mermaid
flowchart TD
    classDef hardware fill:#f9d0c4,stroke:#333,stroke-width:2px,color:#000;
    classDef software fill:#c4e1f9,stroke:#333,stroke-width:2px,color:#000;
    classDef tools fill:#ffe29a,stroke:#333,stroke-width:2px,color:#000;
    classDef hub fill:#e1c4f9,stroke:#333,stroke-width:3px,color:#000;

    Root["Game32 Console Repository"]:::hub

    subgraph FW ["Firmware & Toolchain"]
        direction TB
        F1["firmware/game32_os<br/>Dual-Core ESP-IDF OS & HAL"]:::software
        F2["tools/batch_compile.py<br/>Arduboy-to-ESP32 Batch Compiler"]:::tools
        F1 --> F2
    end

    subgraph HW ["Electronics & Mechanical"]
        direction TB
        H1["hardware/kicad & wiring<br/>Schematic, 2-Layer PCB & BOM"]:::hardware
        H2["enclosure/<br/>Onshape STEP/STL & 3MF Print Files"]:::hardware
        H1 --> H2
    end

    Root --> FW
    Root --> HW

    click F1 "firmware/README.md"
    click F2 "tools/README.md"
    click H1 "hardware/README.md"
    click H2 "enclosure/README.md"
```

---

## Hardware Specifications & Pinout

| Subsystem | Component / Interface | Details / GPIOs |
| :--- | :--- | :--- |
| **MCU** | ELEGOO ESP32 DevKit (`esp32dev`) | Dual-core Xtensa ESP32 (`ESP32-WROOM-32`), 240 MHz, 4 MB Flash |
| **Display** | 2.04" SSD1309 OLED (`0x3C`) | 128×64 monochrome over I2C (`I2C_NUM_0`, 400 kHz): `SDA=GPIO 21`, `SCL=GPIO 22` |
| **D-Pad** | Tactile Switches (`SW1`–`SW4`) | `UP=13`, `DOWN=14`, `LEFT=27`, `RIGHT=26` (active-low pullups) |
| **Action / System** | Tactile Switches (`SW5`–`SW9`) | `A=33`, `B=32`, `START=17`, `SELECT=25`, `KEY=Power/Boost` |
| **Audio** | Passive Buzzer (`BZ1`) | `GPIO 15` via ESP32 LEDC PWM |
| **Storage** | MicroSD Reader (`SPI3_HOST`) | `MOSI=23`, `MISO=19`, `CLK=18`, `CS=4` |
| **Power & Battery** | 3.7 V Li-ion + 5 V Boost + Divider | `100k/100k` voltage divider on `GPIO 34` (`ADC1_CHANNEL_6`), status LED `GPIO 2` |

### Flash Partition Table (`firmware/game32_os/partitions.csv`)

| Name | Type / Subtype | Offset | Size | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `nvs` | `data / nvs` | `0x9000` | `16 KB` | Non-volatile system storage |
| `otadata` | `data / ota` | `0xd000` | `8 KB` | Active boot partition selector |
| `phy_init` | `data / phy` | `0xf000` | `4 KB` | PHY calibration data |
| `ota_0` | `app / ota_0` | `0x10000` | `768 KB` | **Game32 OS** (boot menu & OTA loader) |
| `ota_1` | `app / ota_1` | `0xD0000` | `2944 KB` | **Active Game Slot** (flashed from SD `.bin`) |

---

## Repository Structure

| Path | Description | Docs |
| :--- | :--- | :--- |
| `firmware/game32_os/` | PlatformIO + ESP-IDF OS launcher, HAL managers, state machine, and `NativeEngine` | [firmware/README.md](firmware/README.md) |
| `tools/` | Python batch compiler (`batch_compile.py`) for converting Arduboy sketches to ESP32 `.bin` | [tools/README.md](tools/README.md) |
| `hardware/` | KiCad schematic/PCB (`kicad/`), Gerber/BOM exports (`manufacturing/`), and wiring diagrams (`wiring/`) | [hardware/README.md](hardware/README.md) |
| `enclosure/` | Onshape shell & button CAD files (`.step`, `.stl`) and Bambu Lab `.3mf` print profile | [enclosure/README.md](enclosure/README.md) |
| `docs/assets/` | Hardware photos, PCB renders, and CAD screenshots | — |

> **Note**: The standalone hardware bring-up test sketch (`Game32_Hardware_Test`) is archived on the `archive/hardware-test` branch (and original `main` history).

---

## Quick Start (Build & Flash Game32 OS)

Requires [PlatformIO CLI](https://platformio.org/) (`pio`).

```bash
# Build Game32 OS
pio run -d firmware/game32_os

# Flash to ESP32 over USB and open serial monitor (115200 baud)
pio run -d firmware/game32_os -t upload -t monitor
```

### SD Card Layout
Insert a FAT32-formatted microSD card; on first boot, `SDManager` initializes the directory structure automatically:
```text
/sd/
├── apps/            # Utility .bin images
├── games/arduboy/   # Compiled Arduboy .bin images
└── saves/           # Per-game 1 KB EEPROM save files (<game>.sav)
```

---

## License & Third-Party Notices

- Project hardware & firmware source: [MIT License](LICENSE)
- Third-party libraries (`FixedPoints`, `ArduboyPlaytune`): [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)
