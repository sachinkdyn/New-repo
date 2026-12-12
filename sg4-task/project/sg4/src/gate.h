#ifndef GATE_H
#define GATE_H
#include <stdint.h>

/* The gate controller, in gate.c. main.c calls these from one thread only. */

/* Inputs, sampled by main.c at the start of every 1 ms tick. */
struct gate_in {
	uint8_t closed_lim;  /* closed limit switch, 1 = made (raw contact, it bounces) */
	uint8_t open_lim;    /* open limit switch, 1 = made (raw contact, it bounces) */
	uint8_t beam_broken; /* photo-eye, 1 = beam broken */
	uint8_t btn;         /* 1 = one press of the wall button / remote since the last tick */
	uint8_t drive_fault; /* MD-40 FAULT output, 1 = the drive has tripped */
};

/* Output bits returned by gate_tick(). */
#define GATE_EN   0x1  /* MD-40 EN:  1 = run */
#define GATE_DIR  0x2  /* MD-40 DIR: 1 = open, 0 = close */
#define GATE_BRK  0x4  /* MD-40 BRK: 1 = dynamic brake */

void gate_init(void);

/* Called by main.c once per 1 ms tick. now_ms counts ticks since boot.
   Returns the outputs; main.c drives the three pins from them until the next tick,
   switching outputs off before it switches outputs on. */
int gate_tick(uint32_t now_ms, const struct gate_in *in);

#endif
