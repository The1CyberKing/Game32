[← Back to Root README](../README.md)

# Game32 Hardware (PCB & Wiring)

KiCad schematics, 2-layer PCB layout, manufacturing exports, and breadboard-to-PCB wiring diagrams for the **Game32** handheld console.

| KiCad 2-Layer Layout | Assembled PCB (Front) | Assembled PCB (Back) |
| :---: | :---: | :---: |
| ![KiCad PCB](../docs/assets/pcb_kicad.png) | ![PCB Front](../docs/assets/physical_pcb1.jpeg) | ![PCB Back](../docs/assets/physical_pcb2.jpeg) |

---

## PCB Architecture (`hardware/kicad/`)

- **Project Files**: `Game32.kicad_pro`, `Game32.kicad_sch`, `Game32.kicad_pcb`
- **Custom Libraries**:
  - `Custom Devkits.kicad_sym` / `Custom Devkits.pretty/ELEGOO ESP32 DevKit Type C V1.kicad_mod`
  - `Game32_Power.kicad_sym` / `Custom_Power.pretty/5V_Boost_Converter.kicad_mod`
- **Layout Notes**:
  - Dual-sided **GND** copper pours for shielding and return paths.
  - Split dual-via power routing on the 5 V boost rail to reduce trace resistance and thermal rise.
  - Integrated `100k / 100k` resistor divider (`R1`, `R2`) feeding battery voltage into `GPIO 34` (`ADC1_CHANNEL_6`), plus decoupling capacitors (`C1`–`C3`).

### Bill of Materials (`hardware/manufacturing/bom.csv`) & Core Modules

| Designator | Part / Value | Package / Footprint | Qty | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `ELEGOO_ESP1` | ELEGOO ESP32 DevKit Type-C V1 | Custom DevKit footprint | 1 | Dual-core Xtensa ESP32 |
| `TFT1` | `OLED_DISPLAY` (2.04" 128×64 SSD1309 I2C OLED) | Custom header | 1 | Connected on I2C (`GPIO 21/22`, `0x3C`) |
| `SD_READER1` | `SD_CARD_READER` (MicroSD SPI Breakout) | Custom header | 1 | Connected on `SPI3_HOST` (`GPIO 18/19/23/4`) |
| `PD1` | `POWER_DELIVERY` (5 V Boost & Charger Module) | `5V_Boost_Converter` | 1 | Powered by 3.7 V cell (`BT1`) |
| `BT1` | `Battery_Cell` | — | 1 | 3.7 V Li-ion battery |
| `BZ1` | Passive Buzzer | Through-hole | 1 | Driven via LEDC PWM on `GPIO 15` |
| `SW1`–`SW7`, `SW9` | Tactile Switches | `SW_Push` | 8 | `UP`, `DOWN`, `LEFT`, `RIGHT`, `SELECT`, `START`, `A`, `B` |
| `SW8` | Power / Boost Key Switch | `SW_Push` | 1 | Wired to boost module `Key` pin |
| `C1`, `C2`, `C3` | `103p` (`C1710`) | `0805` | 3 | Decoupling / filtering |
| `R1`, `R2` | `100k` (`C149504`) | `0805` | 2 | Battery ADC voltage divider |

---

## Manufacturing Package (`hardware/manufacturing/`)

Ready-to-order fabrication outputs generated from `Game32.kicad_pcb`:
- `Game32.zip` — Gerber & drill archive
- `bom.csv` — SMD BOM with LCSC part numbers
- `positions.csv` — Pick-and-place coordinates
- `designators.csv` & `netlist.ipc` — Reference designator map and IPC-D-356 netlist

*(Local KiCad scratch directories such as `production/`, `Game32-backups/`, and `backups/` are gitignored.)*

---

## Wiring & Prototyping (`hardware/wiring/`)

- **`Wiring Diagram V1.png`** — Initial prototype wiring diagram.
- **`Wiring Diagram V2.jpg`** — Final schematic wiring adding Start/Select switches, audio filtering, and power delivery routing.

| Breadboard Bring-Up | SSD1309/OLED Test | Final Wiring (V2) |
| :---: | :---: | :---: |
| ![Breadboard](../docs/assets/breadboard_setup.jpeg) | ![OLED Test](../docs/assets/spotify_test.jpeg) | ![Wiring V2](wiring/Wiring%20Diagram%20V2.jpg) |
