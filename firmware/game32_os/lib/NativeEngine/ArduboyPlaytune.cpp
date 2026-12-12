/**
 * @file ArduboyPlaytune.cpp
 * ESP32 port of ArduboyPlaytune using a FreeRTOS task and AudioEngine.
 *
 * Ported from Game32 Arduboy2ESP32 HAL onto AudioEngine.
 */

#include "ArduboyPlaytune.h"
#include "AudioEngine.h"
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>

static const uint8_t _midi_byte_note_frequencies[48] PROGMEM = {
    16,  17,  18,  19,  21,  22,  23,  24,  26,  28,  29,  31,  33,  35,  37,  39,
    41,  44,  46,  49,  52,  55,  58,  62,  65,  69,  73,  78,  82,  87,  92,  98,
    104, 110, 117, 123, 131, 139, 147, 156, 165, 175, 185, 196, 208, 220, 233, 247};

static const unsigned int _midi_word_note_frequencies[80] PROGMEM = {
    262,   277,   294,   311,   330,   349,   370,   392,   415,   440,   466,   494,
    523,   554,   587,   622,   659,   698,   740,   784,   831,   880,   932,   988,
    1047,  1109,  1175,  1245,  1319,  1397,  1480,  1568,  1661,  1760,  1865,  1976,
    2093,  2217,  2349,  2489,  2637,  2794,  2960,  3136,  3322,  3520,  3729,  3951,
    4186,  4435,  4699,  4978,  5274,  5588,  5920,  6272,  6645,  7040,  7459,  7902,
    8372,  8870,  9397,  9956,  10548, 11175, 11840, 12544, 13290, 14080, 14917, 15804,
    16744, 17740, 18795, 19912, 21096, 22351, 23680, 25088};

bool (*ArduboyPlaytune::s_outputEnabled)() = nullptr;
static TaskHandle_t s_playtuneTaskHandle = nullptr;
static const uint8_t* s_scoreStart = nullptr;
static const uint8_t* s_scoreCursor = nullptr;
static volatile bool s_isPlaying = false;
static volatile bool s_isMutedByTone = false;

ArduboyPlaytune game32_tunes(Arduboy2Audio::enabled);

void ArduboyPlaytune::playtuneTask(void* pvParameters) {
    (void)pvParameters;
    while (true) {
        if (s_isPlaying && s_scoreCursor != nullptr) {
            uint8_t cmd = pgm_read_byte(s_scoreCursor++);
            if (cmd < 0x80) {
                vTaskDelay(pdMS_TO_TICKS(cmd));
            } else {
                uint8_t opcode = cmd & 0xf0;
                if (opcode == TUNE_OP_STOPNOTE) {
                    AudioEngine::getInstance().playTone1(0);
                } else if (opcode == TUNE_OP_PLAYNOTE) {
                    uint8_t note = pgm_read_byte(s_scoreCursor++);
                    uint16_t freq = 0;
                    if (note < 48) {
                        freq = pgm_read_byte(_midi_byte_note_frequencies + note) / 2;
                    } else if (note < 128) {
                        freq = pgm_read_word(_midi_word_note_frequencies + note - 48) / 2;
                    }
                    if (s_outputEnabled && !s_outputEnabled()) freq = 0;
                    if (s_isMutedByTone) freq = 0;
                    AudioEngine::getInstance().playTone1(freq);
                } else if (opcode == TUNE_OP_RESTART) {
                    s_scoreCursor = s_scoreStart;
                } else if (opcode == TUNE_OP_STOP) {
                    s_isPlaying = false;
                    AudioEngine::getInstance().playTone1(0);
                }
            }
        } else {
            vTaskDelay(pdMS_TO_TICKS(10));
        }
    }
}

ArduboyPlaytune::ArduboyPlaytune(bool (*outEn)()) {
    s_outputEnabled = outEn;
}

void ArduboyPlaytune::initChannel(uint8_t pin) {
    (void)pin;
    AudioEngine::getInstance().init();
    if (s_playtuneTaskHandle == nullptr) {
        xTaskCreate(playtuneTask, "Playtune", 2048, nullptr, 1, &s_playtuneTaskHandle);
    }
}

void ArduboyPlaytune::playScore(const uint8_t* score) {
    s_isPlaying = false;
    s_scoreStart = score;
    s_scoreCursor = score;
    s_isPlaying = true;
}

void ArduboyPlaytune::stopScore() {
    s_isPlaying = false;
    AudioEngine::getInstance().playTone1(0);
}

void ArduboyPlaytune::closeChannels() {
    stopScore();
}

bool ArduboyPlaytune::playing() {
    return s_isPlaying;
}

void ArduboyPlaytune::tone(unsigned int frequency, unsigned long duration) {
    if (s_outputEnabled && !s_outputEnabled()) return;
    AudioEngine::getInstance().playTone2(static_cast<uint16_t>(frequency));
    if (duration > 0) {
        vTaskDelay(pdMS_TO_TICKS(duration));
        AudioEngine::getInstance().playTone2(0);
    }
}

void ArduboyPlaytune::toneMutesScore(bool mute) {
    s_isMutedByTone = mute;
}
