/**
 * @file ArduboyPlaytune.h
 * ESP32 port of ArduboyPlaytune backed by AudioEngine.
 *
 * Original: Copyright (c) 2016, Chris J. Martinez, Kevin Bates, Josh Goebel, Scott Allen.
 * Based on Playtune (c) 2011, 2015, Len Shustek. MIT License.
 */

#ifndef ARDUBOY_PLAYTUNE_H
#define ARDUBOY_PLAYTUNE_H

#include "Arduboy2ESP.h"

#define AVAILABLE_TIMERS 2

// Score opcodes
#define TUNE_OP_PLAYNOTE 0x90
#define TUNE_OP_STOPNOTE 0x80
#define TUNE_OP_RESTART 0xe0
#define TUNE_OP_STOP 0xf0

class ArduboyPlaytune {
public:
    ArduboyPlaytune(bool (*outEn)());
    static void initChannel(uint8_t pin);
    void playScore(const uint8_t* score);
    void stopScore();
    void closeChannels();
    bool playing();
    void tone(unsigned int frequency, unsigned long duration);
    void toneMutesScore(bool mute);

private:
    static bool (*s_outputEnabled)();
    static void playtuneTask(void* pvParameters);
};

extern ArduboyPlaytune game32_tunes;

#endif // ARDUBOY_PLAYTUNE_H
