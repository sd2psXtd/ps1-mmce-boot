#ifndef FPSXB_CARD_READER_H
#define FPSXB_CARD_READER_H

#include <stdint.h>

/* Implemented by the polling transport; failed packets perform no more I/O. */
static uint8_t cardByte(uint8_t tx, int ack, int* valid);
static void cardBaud(uint16_t reload);

static void cardExpect(uint8_t expected, int ack, int* valid) {
    uint8_t received = cardByte(0, ack, valid);
    if (*valid && received != expected) *valid = 0;
}

/* Sony 0x52 has checksum/terminal bytes; MMCE 0x42 has a continuous payload
   terminated by deselection, without a Sony footer or extra dummy clocks. */
static int cardReadPacket(uint32_t frame, uint8_t* buffer, uint32_t size,
                          char mode, uint16_t bulkBaud) {
    uint8_t hi = (uint8_t)(frame >> 8);
    uint8_t lo = (uint8_t)frame;
    uint8_t sum = hi ^ lo;
    uint8_t checksum;
    uint32_t i;
    int valid = buffer && frame < 1024 && size &&
                (mode == 'R' ? size == 128 : mode == 'B' && bulkBaud &&
                 !(size % 128) && size <= (1024 - frame) * 128);

    (void)cardByte(0x81, 1, &valid);
    (void)cardByte((uint8_t)mode, 1, &valid);
    cardExpect(0x5a, 1, &valid);
    cardExpect(0x5d, 1, &valid);
    (void)cardByte(hi, 1, &valid);
    (void)cardByte(lo, 1, &valid);
    cardExpect(0x5c, 1, &valid);
    cardExpect(0x5d, 1, &valid);
    cardExpect(hi, 1, &valid);
    cardExpect(lo, 1, &valid);
    if (valid && mode == 'B') cardBaud(bulkBaud);
    for (i = 0; i < size && valid; ++i) {
        buffer[i] = cardByte(0, 1, &valid);
        sum ^= buffer[i];
    }
    if (mode == 'R') {
        checksum = cardByte(0, 1, &valid);
        cardExpect(0x47, 0, &valid);
        if (valid && checksum != sum) valid = 0;
    }
    return valid;
}

#endif
