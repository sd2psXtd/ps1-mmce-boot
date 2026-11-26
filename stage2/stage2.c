/* FreePSXBoot fast-load stage 2 for MMCE devices (slot 1).
 *
 * The FreePSXBoot exploit loads this program into high RAM. It locates the
 * payload header frame on the card with standard Sony 0x52 reads at reload
 * 0x88, calibrates the fastest reliable reload for the MMCE bulk command
 * 0x42 (starting at 0x11, verifying the header twice per candidate), reads the
 * payload in one 0x42 transfer and enters it through BIOS FlushCache
 * (handoff.s). Progress is shown as full-screen colours, written to the GPU
 * without depending on its interrupts:
 *   red     entry (crt0.s)            blue    C entry, BSS cleared
 *   cyan    header search             magenta reload calibration
 *   green   payload transfer          white   handoff
 *   orange  calibration/payload error yellow  no payload header found
 *
 * Based on FreePSXBoot's stage 2 (MIT, see LICENSE.freepsxboot).
 */
#include <stdint.h>

#include "cop0.h"
#include "djbhash.h"
#include "hwregs.h"
#include "irq.h"

static void busyLoop(int delay) {
    for (; delay >= 0; delay--) __asm__ __volatile__("");
}

/* Write-only checkpoints must not depend on GPU IRQs or GPUSTAT polling. */
static void checkpoint(uint32_t color) {
    GPU_DATA = 0x02000000U | color;
    GPU_DATA = 0;
    GPU_DATA = 0x00f00140U;
}

static void checkpointInit(void) {
    int pal = *(volatile uint8_t*)0xbfc7ff52 == 'E';

    GPU_STATUS = 0;
    busyLoop(0x40000);
    GPU_STATUS = 0x04000000U;
    GPU_STATUS = pal ? 0x08000009U : 0x08000001U;
    GPU_STATUS = 0x06c60260U;
    GPU_STATUS = pal ? 0x07048c33U : 0x07040010U;
    checkpoint(0x00ff0000U); /* Blue: C entry and BSS clearing completed. */
    GPU_STATUS = 0x05000000U;
    GPU_STATUS = 0x03000000U;
}

/* Keep calibration failures recoverable: sd2psXtd normally replies far sooner
   than this, while original cards can delay an ACK by about one millisecond. */
enum { SIO_TIMEOUT = 400000, CALIBRATION_READS = 2 };

static int waitSio(uint16_t flags) {
    unsigned timeout = SIO_TIMEOUT;
    while (!(SIOS[0].stat & flags))
        if (!--timeout) return 0;
    return 1;
}

static int waitAckReleased(void) {
    unsigned timeout = SIO_TIMEOUT;
    while (SIOS[0].stat & 0x80)
        if (!--timeout) return 0;
    return 1;
}

/* Command 0x42 bulk payload transfer: start at the 0x11 candidate
   and validate it before loading. Header discovery uses standard 0x88. */
#ifndef BULK_BAUD_RELOAD
#define BULK_BAUD_RELOAD 0x11
#endif
#ifndef BULK_BAUD_AUTOCALIBRATE
#define BULK_BAUD_AUTOCALIBRATE 1
#endif

#if BULK_BAUD_AUTOCALIBRATE
static uint8_t calibration[128];
#endif

static void resetSio(void) {
    SIOS[0].ctrl = 0x40;
    SIOS[0].baudRate = 0x88;
    SIOS[0].mode = 13;
    SIOS[0].ctrl = 0;
    IREG = ~IRQ_CONTROLLER;
    busyLoop(1000);
}

/* Slot 1 (port 1) select. */
static uint16_t cardControl(void) {
    return 0x1003;
}

static uint8_t cardByte(uint8_t tx, int ack, int* valid) {
    uint8_t received = 0xff;

    if (*valid) {
        *valid = waitAckReleased();
        if (*valid) {
            /* Clear the CPU latch before the SIO latch, and both BEFORE TX.
               Clearing either after TX can discard the current byte's ACK. */
            IREG = ~IRQ_CONTROLLER;
            SIOS[0].ctrl = cardControl() | 0x10;
            *valid = waitSio(1);
        }
        if (*valid) {
            SIOS[0].fifo = tx;
            *valid = waitSio(2);
        }
        if (*valid) {
            received = SIOS[0].fifo;
            if (SIOS[0].stat & 8) *valid = 0;
        }
        if (*valid && ack) *valid = waitSio(0x200) && waitAckReleased();
        if (*valid && SIOS[0].baudRate == 0x88) busyLoop(50);
    }
    return received;
}

static void cardBaud(uint16_t reload) {
    SIOS[0].baudRate = reload;
}

#include "card_reader.h"

static int mcReadFrame(uint32_t frame, uint8_t* buffer, uint32_t size,
                       char mode, uint16_t bulkBaud) {
    int complete;

    resetSio();
    SIOS[0].ctrl = cardControl();
    busyLoop(300);
    complete = cardReadPacket(frame, buffer, size, mode, bulkBaud);
    resetSio();
    return complete;
}

#if BULK_BAUD_AUTOCALIBRATE
static int sameBytes(const uint8_t* a, const uint8_t* b, unsigned size) {
    while (size--)
        if (*a++ != *b++) return 0;
    return 1;
}

static uint16_t slowerBulkBaud(uint16_t baud) {
    return baud < 0x44 ? (uint16_t)(baud * 2U) : 0x88;
}
#endif

/* The header was found with a normal, standard-clock R read. Re-read it twice
   through B at each candidate speed, so a failed probe cannot corrupt stage3. */
static uint16_t calibrateBulkBaud(uint32_t frame, const uint8_t reference[128]) {
#if BULK_BAUD_AUTOCALIBRATE
    uint16_t baud = BULK_BAUD_RELOAD;
    while (1) {
        checkpoint(0x00ff00ffU); /* Magenta: calibration probe. */
        int valid = 1;
        for (unsigned read = 0; read < CALIBRATION_READS; ++read) {
            if (!mcReadFrame(frame, calibration, sizeof(calibration), 'B', baud) ||
                !sameBytes(calibration, reference, sizeof(calibration))) {
                valid = 0;
                break;
            }
        }
        if (valid) return baud;
        if (baud == 0x88) return 0;
        baud = slowerBulkBaud(baud);
    }
#else
    (void)frame;
    (void)reference;
    return BULK_BAUD_RELOAD;
#endif
}

// djbHash("FREEPSXBOOT FASTLOAD PAYLOAD", SIG_LEN) = 0x7d734e54
static const int SIG_LEN = 28;
static const uint32_t c_signatureHash = 0x7d734e54;

/* The magic frame the builder inserts between stage 2 and the payload. */
union Header {
    struct {
        uint32_t pc;
        uint32_t gp;
        uint32_t sp;
        uint8_t* tload;
        uint32_t frames;
        char signature[];
    };
    uint8_t buffer[128];
};

extern __attribute__((noreturn)) void handoff(const union Header* header);

__attribute__((noreturn)) void main() {
    checkpointInit();
    writeCOP0Status(0);
    IMASK = 0;

    // Reset the SIO in case stage 1 occurred midway through a card transaction.
    resetSio();
    checkpoint(0x00ffff00U); /* Cyan: standard-speed header discovery. */

    union Header header;

    int gotHeader = 0;
    // Scan the card from frame 64 for the magic header, then load the payload
    // that follows it.
    for (uint32_t frame = 64; frame < 1024; frame++) {
        if (gotHeader) {
            uint16_t baud = calibrateBulkBaud(frame - 1, header.buffer);
            checkpoint(0x0000ff00U); /* Green: bulk payload transfer. */
            if (baud && mcReadFrame(frame, header.tload, header.frames*0x80, 'B', baud)) {
                checkpoint(0x00ffffffU); /* White: payload handoff. */
                handoff(&header);
            }
            checkpoint(0x000080ffU); /* Orange: calibration or payload failure. */
            while (1)
                ;
        } else {
            if (!mcReadFrame(frame, header.buffer, 0x80, 'R', 0x88)) continue;
            // Only a hash of the signature is stored, to save rodata space.
            if (djbHash(header.signature, SIG_LEN) == c_signatureHash) {
                gotHeader = 1;
            }
        }
    }

    checkpoint(0x0000ffffU); /* Yellow: no valid payload header found. */
    while (1)
        ;
}
