/* SG-4 gate controller, revision for the RD-1 reversing relay drive.
   RD-1 takes EN and DIR only and reverses on the fly, so a reversal is a DIR change with
   EN held high. BRK is not connected on RD-1 units and stays low. */
#include <stdint.h>
#include "gate.h"

#define AUTO_CLOSE_MS   15000u
#define BEAM_CLEAR_MS    5000u

enum where { AT_CLOSED, AT_OPEN, MID };

static int running;        /* EN high */
static int dir_open;       /* DIR level, and the direction of the last run */
static enum where where;
static int auto_armed;     /* waiting to close by itself */
static uint32_t open_at_ms, clear_since_ms;
static int beam_was;

void gate_init(void)
{
	running = 0;
	dir_open = 0;
	where = AT_CLOSED;
	auto_armed = 0;
	beam_was = 0;
	clear_since_ms = 0;
}

static void run(int open)
{
	dir_open = open;
	running = 1;
	auto_armed = 0;
	where = MID;
}

static void stop(enum where w)
{
	running = 0;
	where = w;
}

int gate_tick(uint32_t now_ms, const struct gate_in *in)
{
	if (in->beam_broken) {
		clear_since_ms = now_ms;
	} else if (beam_was) {
		clear_since_ms = now_ms;
	}
	beam_was = in->beam_broken;

	if (running) {
		if (dir_open && in->open_lim) {
			stop(AT_OPEN);
			auto_armed = 1;
			open_at_ms = now_ms;
		} else if (!dir_open && in->closed_lim) {
			stop(AT_CLOSED);
		} else if (!dir_open && in->beam_broken) {
			run(1);                       /* reverse at once */
		} else if (in->btn) {
			stop(MID);
		}
	} else if (in->btn) {
		if (where == AT_CLOSED) {
			run(1);
		} else if (where == AT_OPEN) {
			if (!in->beam_broken) run(0);
		} else if (dir_open) {
			if (!in->beam_broken) run(0);
		} else {
			run(1);
		}
	} else if (auto_armed && where == AT_OPEN && !in->beam_broken) {
		if (now_ms - open_at_ms >= AUTO_CLOSE_MS && now_ms - clear_since_ms >= BEAM_CLEAR_MS) {
			run(0);
		}
	}
	return (running ? GATE_EN : 0) | (dir_open ? GATE_DIR : 0);
}
