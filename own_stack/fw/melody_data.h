#pragma once

struct MelodySeg {
    unsigned short freq_hz;   /* 0 = pauza/cisza */
    unsigned short dur_ms;    /* czas w milisekundach */
};

extern const MelodySeg kMelodyData[];
extern const unsigned kMelodyDataCount;
