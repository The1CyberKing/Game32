#!/usr/bin/env python3
import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

# Force line-buffered output even when piped (e.g. `./batch_compile.py | tee log.txt`).
sys.stdout.reconfigure(line_buffering=True)

# ==========================================
# CONFIGURATION
# ==========================================
REPO_ROOT_DIR = Path(__file__).resolve().parent.parent
GAME32_ROOT_DIR = REPO_ROOT_DIR / "firmware" / "game32_os"
GAME32_LIB_DIR = GAME32_ROOT_DIR / "lib"
GAME32_INCLUDE_DIR = GAME32_ROOT_DIR / "include"

SOURCE_EXTENSIONS = {".ino", ".cpp", ".cc", ".c", ".h", ".hpp", ".bin", ".s", ".S"}

BUNDLED_ARDUBOY_FILES = {
    "arduboy.cpp",
    "arduboy.h",
    "arduboy2.cpp",
    "arduboy2.h",
    "arduboy2core.cpp",
    "arduboy2core.h",
    "arduboy2audio.cpp",
    "arduboy2audio.h",
    "arduboytones.cpp",
    "arduboytones.h",
    "arduboyplaytune.cpp",
    "arduboyplaytune.h",
    "abprinter.cpp",
    "abprinter.h",
    "myarduboyplaytune.cpp",
}


def find_game_units(games_dir: Path):
    units = []
    for entry in sorted(games_dir.iterdir()):
        if not entry.is_dir():
            continue

        has_own_ino = any(f.suffix.lower() == ".ino" for f in entry.glob("*"))
        sub_games = [
            d for d in sorted(entry.iterdir())
            if d.is_dir() and any(f.suffix.lower() == ".ino" for f in d.glob("*"))
        ]

        if not has_own_ino:
            if len(sub_games) >= 2:
                print(f"[i] '{entry.name}' looks like a collection of {len(sub_games)} games.")
                for sub in sub_games:
                    units.append((f"{entry.name}__{sub.name}", sub))
            elif len(sub_games) == 1:
                units.append((entry.name, sub_games[0]))
            else:
                units.append((entry.name, entry))
        else:
            units.append((entry.name, entry))
    return units


def setup_workspace(workspace: Path, output_dir: Path):
    src_dir = workspace / "src"
    workspace.mkdir(parents=True, exist_ok=True)
    if src_dir.exists():
        shutil.rmtree(src_dir, ignore_errors=True)
    src_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    create_pio_ini(workspace)
    print(f"[*] Workspace initialized at {workspace}")


def create_pio_ini(workspace: Path, game_name: str = "default"):
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", game_name)

    # Disable ESP-IDF -Werror defaults so legacy Arduino game code compiles cleanly
    with open(workspace / "sdkconfig.defaults", "w", encoding="utf-8") as f:
        f.write("CONFIG_COMPILER_WARN_ERROR=n\nCONFIG_COMPILER_DISABLE_DEFAULT_ERRORS=y\n")

    ini_content = f"""[platformio]
src_dir = src

[env:esp32dev]
platform = espressif32
board = esp32dev
framework = arduino
board_build.flash_mode = dout
board_build.flash_size = 2MB
board_upload.flash_size = 2MB
lib_extra_dirs = {GAME32_LIB_DIR}
lib_deps =
lib_ignore =
    Arduboy2-upstream
    ArduboyTones-upstream
    ArduboyPlaytune-upstream
    StateMachine
    BatteryManager
    SDManager
lib_ldf_mode = deep+
board_build.f_cpu = 240000000L
build_src_filter = +<*> -<**/*.c>
build_flags =
    -O3
    -w
    -fpermissive
    -Wno-error
    -DHAS_EEPROM_STUBS
    -D PROGMEM=
    -D pgm_read_word_near=pgm_read_word
    -D pgm_read_byte_near=pgm_read_byte
    -D pgm_read_ptr_near=pgm_read_ptr
    -I "{GAME32_INCLUDE_DIR}"
    -I "{GAME32_LIB_DIR}/NativeEngine"
    -I "{GAME32_LIB_DIR}/DisplayManager"
    -I "{GAME32_LIB_DIR}/InputManager"
    -I "{GAME32_LIB_DIR}/AudioEngine"
    -I "{GAME32_LIB_DIR}/PowerManager"
    -D GAME_NAME=\\"{safe_name}\\"
"""
    with open(workspace / "platformio.ini", "w", encoding="utf-8") as f:
        f.write(ini_content)


def patch_source_content(content: str, has_custom_point: bool) -> str:
    # Patch 1: Replace Arduino binary macros (B010) with standard C++14 binary literals (0b010)
    content = re.sub(r"\bB([01]{2,8})\b", r"0b\1", content)

    # Patch 2: Strip out 16-bit pointer truncations in pgm_read_* on 32-bit ESP32
    content = re.sub(r"pgm_read_(word|byte|ptr|dword|float)\s*\(\s*\(uint16_t\)\s*&?", r"pgm_read_\1(&", content)
    content = re.sub(r"pgm_read_(word|byte|ptr|dword|float)\s*\(\s*\(uint16_t\)\s*", r"pgm_read_\1(", content)

    # Patch 2a: Convert pgm_read_word to pgm_read_ptr when reading pointers from PROGMEM arrays
    content = re.sub(r"(pgm_read_[a-zA-Z0-9_]+)\s*\(\s*pgm_read_word(?:_near|_far)?\s*\(", r"\1(pgm_read_ptr(", content)
    content = re.sub(r"\(\s*(?:const\s+)?uint8_t\s*\*\s*\)\s*pgm_read_word(?:_near|_far)?\s*\(", r"(const uint8_t*)pgm_read_ptr(", content)

    # Patch 2b: Catch common Arduboy sprite array pointer reads passed directly as arguments
    content = re.sub(
        r"pgm_read_word(?:_near|_far)?\s*\(\s*(&?\s*[a-zA-Z0-9_]*(?:bitmap|image|sprite|mask)[a-zA-Z0-9_]*(?:\s*\[[^\]]*\])?)\s*\)",
        r"pgm_read_ptr(\1)",
        content,
        flags=re.IGNORECASE,
    )

    # Patch 2c: Fix pgm_read_word used to read 4-byte pointer-array elements
    content = re.sub(
        r"\(\s*((?:const\s+)?(?:uint8_t|uint16_t|int8_t|byte))\s*\*+\s*\)\s*pgm_read_word\s*\(",
        r"(\1*)(uintptr_t)pgm_read_ptr(",
        content,
    )
    content = re.sub(
        r"\(\s*((?:const\s+)?(?:uint8_t|uint16_t|int8_t|byte))\s*\*\*\s*\)\s*pgm_read_word\s*\(",
        r"(\1**)(uintptr_t)pgm_read_ptr(",
        content,
    )

    # Patch 2d: Fix double-pointer pgm_read_ptr casts
    content = re.sub(r"(uint8_t\s*\*\*\s*\w+\s*=\s*)\(uint8_t\s*\*\)", r"\1(uint8_t**)", content)

    # Patch 2e: Fix pgm_read_word cast to function-pointer types
    content = re.sub(r"\(\s*([\w]+\s*::\s*[\w]+Ptr)\s*\)\s*pgm_read_word\s*\(", r"(\1)(uintptr_t)pgm_read_ptr(", content)
    content = re.sub(r"\(\s*([\w\s\*]+\(\s*\*\s*\)\s*\([^)]*\))\s*\)\s*pgm_read_word\s*\(", r"(\1)(uintptr_t)pgm_read_ptr(", content)

    # Patch 3: MyArduboy wrapper compatibility
    content = re.sub(r"^[ \t]*#error.*$", r"// removed error", content, flags=re.MULTILINE)
    content = re.sub(
        r"static\s+void\s+drawText\s*\(\s*const\s+char\s*\*\s*p\s*,\s*int\s+([a-zA-Z_]+)\s*\)\s*;",
        r"static void drawText(const char *p, int16_t \1);",
        content,
    )

    # Patch 4: Fix C++ strictness for extern followed by static handleDPad / eep*
    content = re.sub(r"static\s+((?:void|uint8_t|uint16_t|uint32_t)\s+(?:handleDPad|eep[A-Za-z0-9_]+))", r"\1", content)

    # Patch 5: Replace AVR headers with Arduino.h while preserving avr/eeprom.h and EEPROM.h
    content = re.sub(r"#include\s+<avr/eeprom\.h>", r"#include <avr/eeprom.h>", content)
    content = re.sub(r"#include\s+<EEPROM\.h>", r"#include <EEPROM.h>", content)
    content = re.sub(r"#include\s+<avr/[^>]+>", r"#include <Arduino.h>", content)

    # Patch 6: Upgrade Arduboy 1.0 APIs and map arduboy.tunes -> game32_tunes
    content = re.sub(r"\bEEPROM\.update\b", "EEPROM.write", content)
    content = re.sub(r'#include\s*[<"]Arduboy\.h[>"]', r"#include <Arduboy2.h>", content)
    content = re.sub(r"\bArduboy\s+arduboy\s*;", r"Arduboy2 arduboy;", content)
    content = re.sub(r"\bArduboy\b", r"Arduboy2", content)
    content = re.sub(r"//\s*#define\s+USE_ARDUBOY2_LIB", r"#define USE_ARDUBOY2_LIB", content)
    content = re.sub(r"\barduboy\.beginNoLogo\(\)", r"arduboy.boot()", content)
    content = re.sub(r"\barduboy\.tunes\b", r"game32_tunes", content)
    content = re.sub(r"\bmin\s*\(", r"_min(", content)
    content = re.sub(r"\bmax\s*\(", r"_max(", content)

    # Patch 7: Keep buttons polling in tight while-wait loops
    content = re.sub(
        r"(while\s*\([^)]*(?:pressed|justPressed)\([^)]*\)[^)]*\)\s*\{)(?!\s*arduboy\.pollButtons\(\);)",
        r"\1\n    arduboy.pollButtons();\n",
        content,
    )

    # Patch 8: Strip trailing PROGMEM qualifiers and flatten local include paths
    content = re.sub(r"(const\s+unsigned\s+char\s+[a-zA-Z0-9_\[\]]+\s*)PROGMEM\s*=\s*\{", r"\1 = {", content)
    content = re.sub(r"(const\s+uint8_t\s+[a-zA-Z0-9_\[\]]+\s*)PROGMEM\s*=\s*\{", r"\1 = {", content)
    content = re.sub(r'#include\s+"(?:[^"]*[/\\])?([^"]+)"', r'#include "\1"', content)
    content = re.sub(r'IMPORT_BIN_FILE\(\s*["\'](?:[^"\'/\\]*[/\\])?([^"\']+)["\']', r'IMPORT_BIN_FILE("src/\1"', content)

    # Patch 9: Legacy Arduboy 1.0 methods & USB check
    content = re.sub(r"\barduboy\.start\(\)", "arduboy.begin()", content)
    content = re.sub(r"\barduboy\.clearDisplay\(\)", "arduboy.clear()", content)
    content = re.sub(r"\bScreenWidth\b", "WIDTH", content)
    content = re.sub(r"\bScreenHeight\b", "HEIGHT", content)
    content = re.sub(r"\bUSBDevice\.configured\(\)", "true", content)
    content = re.sub(r"\.initAudio\([^)]*\)", ".audio.begin()", content)

    if has_custom_point:
        content = re.sub(r"\bPoint\b", "GamePoint", content)
        content = re.sub(r"\bRect\b", "GameRect", content)

    # Patch 10: Rename POSIX-colliding identifiers
    content = re.sub(r"\bmode_t\b", r"arduboy_mode_t", content)
    content = re.sub(r"\bpause\b", r"arduboy_pause", content)

    return content


def compile_game(game_name: str, game_path: Path, workspace: Path, output_dir: Path) -> bool:
    print(f"\n{'=' * 50}")
    print(f"[*] Processing: {game_name}")
    print(f"{'=' * 50}")

    create_pio_ini(workspace, game_name)
    src_dir = workspace / "src"
    if src_dir.exists():
        shutil.rmtree(src_dir, ignore_errors=True)
    src_dir.mkdir(parents=True, exist_ok=True)

    has_custom_point = False
    copied_files = 0
    files_to_process = []

    for file_path in game_path.rglob("*"):
        if file_path.is_file() and file_path.suffix.lower() in SOURCE_EXTENSIONS:
            rel_path = file_path.relative_to(game_path)
            if any(part.startswith(".") or part == "node_modules" for part in rel_path.parts):
                continue

            if any("arduboy" in part.lower() and not part.lower().startswith("myarduboy") for part in rel_path.parts[:-1]):
                continue

            if file_path.name.lower() in BUNDLED_ARDUBOY_FILES:
                continue

            files_to_process.append(file_path)

    for file_path in files_to_process:
        if file_path.suffix.lower() in {".ino", ".cpp", ".cc", ".c", ".h", ".hpp"}:
            content = file_path.read_text(encoding="utf-8", errors="ignore")
            if re.search(r"\bstruct\s+(Point|Rect)\b", content):
                has_custom_point = True

    for file_path in files_to_process:
        dest_file = src_dir / file_path.name
        if file_path.suffix.lower() not in {".ino", ".cpp", ".cc", ".c", ".h", ".hpp"}:
            shutil.copy2(file_path, dest_file)
            continue

        content = file_path.read_text(encoding="utf-8", errors="ignore")
        patched = patch_source_content(content, has_custom_point=has_custom_point)
        dest_file.write_text(patched, encoding="utf-8")
        copied_files += 1

    if copied_files == 0:
        print(f"[!] No source files found for {game_name}. Skipping.")
        return False

    try:
        process = subprocess.run(
            ["pio", "run"],
            cwd=str(workspace),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )

        if process.returncode == 0:
            compiled_bin = workspace / ".pio" / "build" / "esp32dev" / "firmware.bin"
            if compiled_bin.exists():
                final_bin = output_dir / f"{game_name}.bin"
                shutil.copy(compiled_bin, final_bin)
                print(f"[SUCCESS] Compiled and saved: {final_bin.name}")
                return True
            print("[ERROR] Compilation succeeded but firmware.bin is missing.")
            return False

        print(f"[FAILED] Compilation failed for {game_name}.")
        print(process.stdout)
        return False

    except FileNotFoundError:
        print("[!] 'pio' command not found. Ensure PlatformIO is in your PATH.")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="Batch-compile Arduboy games for Game32 ESP32.")
    parser.add_argument("target_game", nargs="?", default=None, help="Optional single game folder name to compile")
    parser.add_argument("--games-dir", type=Path, default=Path("projects"), help="Directory of Arduboy game sources")
    parser.add_argument("--output-dir", type=Path, default=Path("compiled_games"), help="Output directory for .bin files")
    parser.add_argument("--workspace", type=Path, default=Path("batch_workspace"), help="Temporary PlatformIO build workspace")
    args = parser.parse_args()

    if not GAME32_LIB_DIR.exists():
        print(f"[!] ERROR: Cannot find Game32 library directory at {GAME32_LIB_DIR}")
        sys.exit(1)
    if not GAME32_INCLUDE_DIR.exists():
        print(f"[!] ERROR: Cannot find Game32 include directory at {GAME32_INCLUDE_DIR}")
        sys.exit(1)

    games_dir = args.games_dir.resolve()
    output_dir = args.output_dir.resolve()
    workspace = args.workspace.resolve()

    if not games_dir.exists():
        print(f"[!] ERROR: Games directory not found at {games_dir}")
        sys.exit(1)

    setup_workspace(workspace, output_dir)
    games = find_game_units(games_dir)

    success_count, fail_count = 0, 0
    for game_name, game_dir in games:
        if args.target_game and game_name != args.target_game:
            continue
        if (output_dir / f"{game_name}.bin").exists():
            print(f"[-] Skipping {game_name}: Already compiled.")
            continue
        if compile_game(game_name, game_dir, workspace, output_dir):
            success_count += 1
        else:
            fail_count += 1

    print(f"\n{'=' * 50}")
    print("BATCH COMPILATION COMPLETE")
    print(f"Successfully compiled: {success_count}")
    print(f"Failed to compile:   {fail_count}")
    print(f"Binaries saved in:   {output_dir}")
    print(f"{'=' * 50}")


if __name__ == "__main__":
    main()
