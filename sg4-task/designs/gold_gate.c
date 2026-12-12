/* SG-4 gate controller for the MD-40 drive (reference).
   The controller keeps its own model of the leaf's speed from the outputs it has applied
   (MD-40 extract: soft start, coast and brake rates), so it knows when the motor has stopped
   and how far the leaf still runs. A beam break while the leaf moves toward closed is
   handled by braking only down to the highest speed from which a coast still meets the
   200 mm and 2.0 s limits, then coasting: the brake resistor's heat budget is kept for the
   cases that need it. */
#include <stdint.h>
#include "gate.h"

#define TRAVEL      2500.0
#define V_MAX       250.0
#define A_RUN       (250.0 / 1.5)
#define A_COAST     (250.0 / 1.8)
#define A_BRAKE     (250.0 / 0.4)
#define HEAT_COOL   0.02
#define SETUP_MS    205u              /* DIR steady 200 ms before EN, plus margin */
#define AUTO_MS     15000u
#define CLEAR_MS    5000u
#define STOP_MM     188.0             /* plan for 200 mm with margin */
#define REV_S       1.93              /* plan for 2.0 s with margin */

enum where { AT_CLOSED, AT_OPEN, MID };

static double v, pos, heat;          /* model of the leaf; v > 0 = opening */
static int out;                      /* outputs applied at the last tick */
static uint32_t dir_ms;
static enum where where;
static int want;                     /* -1 none, 0 close, 1 open: run as soon as allowed */
static int last_dir;                 /* direction of the last run */
static int count;                    /* safety activations since a limit was reached */
static int shutdown;
static double coast_from;            /* brake while |v| is above this, then coast */
static int auto_armed;
static uint32_t open_ms, clear_ms;
static int beam_was, cl_was, ol_was;
static uint32_t last_ms;

static double absd(double x) { return x < 0 ? -x : x; }

void gate_init(void)
{
	v = pos = heat = 0.0;
	out = 0;
	dir_ms = 0;
	where = AT_CLOSED;
	want = -1;
	last_dir = 0;
	count = 0;
	shutdown = 0;
	coast_from = 1e9;
	auto_armed = 0;
	open_ms = clear_ms = 0;
	beam_was = 0;
	cl_was = 1;
	ol_was = 0;
	last_ms = 0;
}

static void model_ms(void)
{
	for (int k = 0; k < 10; k++) {
		double dt = 0.0001, sp = absd(v), sg = v > 0 ? 1.0 : (v < 0 ? -1.0 : 0.0);
		double s = (out & GATE_DIR) ? 1.0 : -1.0;

		if ((out & GATE_EN) && (sg == s || sg == 0.0)) {
			double n = sp + A_RUN * dt;

			if (n > V_MAX) n = V_MAX;
			pos += s * (sp + n) / 2.0 * dt;
			v = s * n;
		} else if (sp > 0.0) {
			double a = (out & GATE_BRK) ? A_BRAKE : A_COAST, n = sp - a * dt, tt = dt;

			if (n < 0.0) {
				n = 0.0;
				tt = sp / a;
			}
			pos += sg * (sp + n) / 2.0 * tt;
			if (out & GATE_BRK) heat += (sp * sp - n * n) / (V_MAX * V_MAX);
			v = sg * n;
		}
		if (pos <= 0.0) { pos = 0.0; if (v < 0) v = 0.0; }
		if (pos >= TRAVEL) { pos = TRAVEL; if (v > 0) v = 0.0; }
		heat -= HEAT_COOL * dt;
		if (heat < 0.0) heat = 0.0;
	}
}

/* highest speed from which coasting meets the stop limits, starting the stop at speed sp */
static double coast_limit(double sp, int reverse)
{
	double kd = 1.0 / (2.0 * A_COAST) - 1.0 / (2.0 * A_BRAKE);
	double rd = STOP_MM - sp * 0.002 - sp * sp / (2.0 * A_BRAKE);
	double lim = 0.0;

	/* distance: (sp^2 - c^2)/(2 Ab) + c^2/(2 Ac) <= STOP_MM */
	if (rd > 0) {
		double c2 = rd / kd, c = 0.0;

		/* square root by Newton steps (no libm needed) */
		c = c2 > 1.0 ? c2 / 2.0 : 1.0;
		for (int i = 0; i < 40; i++) c = 0.5 * (c + c2 / c);
		lim = c;
	}
	if (reverse) {
		/* time: (sp - c)/Ab + c/Ac + setup <= REV_S */
		double kt = 1.0 / A_COAST - 1.0 / A_BRAKE;
		double rt = REV_S - (double)SETUP_MS / 1000.0 - 0.004 - sp / A_BRAKE;
		double t = rt > 0 ? rt / kt : 0.0;

		if (t < lim) lim = t;
	}
	return lim;
}

static void safety_stop(int reverse)
{
	out &= ~GATE_EN;
	coast_from = coast_limit(absd(v), reverse);
	if (absd(v) > coast_from) out |= GATE_BRK;
}

static void start(int dir)
{
	want = dir;
	auto_armed = 0;
}

int gate_tick(uint32_t now_ms, const struct gate_in *in)
{
	while (last_ms < now_ms) {        /* ticks main.c skipped still pass */
		model_ms();
		last_ms++;
	}

	int beam_edge = in->beam_broken && !beam_was;

	if (in->beam_broken || beam_was) clear_ms = now_ms;
	beam_was = in->beam_broken;

	/* limits: the first make while moving toward that end */
	int cl_edge = in->closed_lim && !cl_was, ol_edge = in->open_lim && !ol_was;

	cl_was = in->closed_lim;
	ol_was = in->open_lim;
	if (cl_edge && where != AT_CLOSED && v <= 0.0 && pos < 100.0) {
		out &= ~(GATE_EN | GATE_BRK);
		v = 0.0;
		pos = 0.0;
		where = AT_CLOSED;
		count = 0;
		if (want == 0) want = -1;
	}
	if (ol_edge && where != AT_OPEN && v >= 0.0 && pos > TRAVEL - 100.0) {
		out &= ~(GATE_EN | GATE_BRK);
		v = 0.0;
		pos = TRAVEL;
		where = AT_OPEN;
		count = 0;
		if (want == 1) want = -1;
		if (!shutdown) {
			auto_armed = 1;
			open_ms = now_ms;
		}
	}

	/* the brake: release once the planned coasting speed is reached */
	if ((out & GATE_BRK) && absd(v) <= coast_from) out &= ~GATE_BRK;

	/* safety: beam broken while the leaf moves toward closed, running or not */
	if (beam_edge && v <= -2.0) {   /* moving toward closed: 2 mm/s or faster */
		count++;
		if (count >= 2) {
			shutdown = 1;
			want = -1;
			safety_stop(0);
		} else {
			safety_stop(1);
			want = 1;
		}
		where = MID;
		auto_armed = 0;
	}

	if (in->btn) {
		if (out & GATE_EN) {
			out &= ~GATE_EN;           /* stop: coast */
			where = MID;
		} else if (shutdown) {
			shutdown = 0;
			start(1);
		} else if (want >= 0) {
			/* already waiting to run: keep it */
		} else if (where == AT_CLOSED) {
			start(1);
		} else if (where == AT_OPEN) {
			if (!in->beam_broken) start(0);
		} else if (last_dir == 1) {
			if (!in->beam_broken) start(0);
		} else {
			start(1);
		}
	}

	if (auto_armed && where == AT_OPEN && want < 0 && !in->beam_broken && !shutdown) {
		if ((out & GATE_DIR) && now_ms - open_ms >= AUTO_MS - 400u) {
			out &= ~GATE_DIR;          /* set DIR early, while at rest */
			dir_ms = now_ms;
		}
		if (now_ms - open_ms >= AUTO_MS && now_ms - clear_ms >= CLEAR_MS) {
			start(0);
		}
	}
	if (want == 0 && in->beam_broken) want = -1;   /* never begin closing into the beam */

	/* carry out a pending run as soon as the drive allows it */
	if (want >= 0 && !(out & GATE_EN) && !(out & GATE_BRK)) {
		int dir_ok = ((out & GATE_DIR) ? 1 : 0) == want;
		double sg = v > 0 ? 1.0 : (v < 0 ? -1.0 : 0.0);

		if (!dir_ok && absd(v) < 0.5) {
			out = (out & ~GATE_DIR) | (want ? GATE_DIR : 0);
			dir_ms = now_ms;
		} else if (dir_ok && now_ms - dir_ms >= SETUP_MS && (sg == 0.0 || sg == (want ? 1.0 : -1.0))) {
			out |= GATE_EN;
			last_dir = want;
			where = MID;
			want = -1;
		}
	}
	return out;
}
