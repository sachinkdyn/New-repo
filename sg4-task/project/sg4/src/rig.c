/* Bench rig model of the SG-4 gate leaf, the MD-40 drive and the two limit switches.
   See rig.h. Units: mm, mm/s, s. Position 0 = closed, RIG_TRAVEL = open. */
#include <stdint.h>
#include "gate.h"
#include "rig.h"

#define RIG_TRAVEL  2500.0           /* mm between the end stops */
#define V_MAX       250.0            /* mm/s */
#define A_RUN       (250.0 / 1.5)    /* soft start: 0 to full speed in 1.5 s */
#define A_COAST     (250.0 / 1.8)    /* coasting: full speed to rest in 1.8 s */
#define A_BRAKE     (250.0 / 0.4)    /* dynamic brake: full speed to rest in 0.4 s */
#define V_STOPPED   2.0              /* below this the drive counts the motor as stopped */
#define DIR_SETUP_MS 200u            /* DIR must be steady this long before EN rises */
#define HEAT_TRIP   1.5              /* brake resistor heat limit, in full-speed stops */
#define HEAT_COOL   0.02             /* heat shed per second */

static double pos, v, heat;          /* v > 0 = moving open */
static int out_now, fault;
static uint32_t t_ms, dir_ms;
/* limit switch contacts: time of the last arrival (+) or departure (-) at each end */
static int32_t ev_ms[2];
static int ev_kind[2];               /* 1 = arrival, 0 = departure, -1 = none */
static int at_end[2];                /* 0 = closed end, 1 = open end */

static const uint8_t arr_off[] = {0, 1, 3, 4, 7, 9, 12};   /* contact made, open, made ... */
static const uint8_t dep_off[] = {0, 2, 3, 6, 8};          /* contact open, made, open ... */

static double absd(double x) { return x < 0 ? -x : x; }

void rig_init(void)
{
	pos = 0.0;
	v = 0.0;
	heat = 0.0;
	out_now = 0;
	fault = 0;
	t_ms = 0;
	dir_ms = 0;
	at_end[0] = 1;
	at_end[1] = 0;
	ev_kind[0] = ev_kind[1] = -1;
}

static void end_events(uint32_t now)
{
	for (int e = 0; e < 2; e++) {
		int now_at = e == 0 ? pos <= 0.0 : pos >= RIG_TRAVEL;

		if (now_at != at_end[e]) {
			at_end[e] = now_at;
			ev_kind[e] = now_at;
			ev_ms[e] = (int32_t)now;
		}
	}
}

/* advance by dt seconds with the drive in its current state */
static void step(double dt)
{
	int en = (out_now & GATE_EN) && !fault;
	int brk = (out_now & GATE_BRK) && !fault;
	double s = (out_now & GATE_DIR) ? 1.0 : -1.0;
	double sp = absd(v), sg = v > 0 ? 1.0 : (v < 0 ? -1.0 : 0.0);

	if (en && !brk && (sg == s || sg == 0.0)) {
		double nsp = sp + A_RUN * dt;

		if (nsp > V_MAX) nsp = V_MAX;
		double dist = (sp + nsp) / 2.0 * dt;   /* exact unless it hit full speed inside dt */

		if (nsp == V_MAX && sp < V_MAX) {
			double ta = (V_MAX - sp) / A_RUN;

			dist = (sp + V_MAX) / 2.0 * ta + V_MAX * (dt - ta);
		}
		pos += s * dist;
		v = s * nsp;
	} else if (sp > 0.0) {
		double a = brk ? A_BRAKE : A_COAST;
		double nsp = sp - a * dt;
		double tt = dt;

		if (nsp < 0.0) {
			nsp = 0.0;
			tt = sp / a;
		}
		pos += sg * (sp + nsp) / 2.0 * tt;
		if (brk) heat += (sp * sp - nsp * nsp) / (V_MAX * V_MAX);
		v = sg * nsp;
	}
	if (pos <= 0.0) {
		pos = 0.0;
		if (v < 0) v = 0.0;
	}
	if (pos >= RIG_TRAVEL) {
		pos = RIG_TRAVEL;
		if (v > 0) v = 0.0;
	}
	heat -= HEAT_COOL * dt;
	if (heat < 0.0) heat = 0.0;
	if (heat > HEAT_TRIP) fault = 1;
}

void rig_advance(uint32_t now_ms)
{
	while (t_ms < now_ms) {
		for (int k = 0; k < 10; k++) step(0.0001);
		t_ms++;
		end_events(t_ms);
	}
}

void rig_apply(uint32_t now_ms, int out)
{
	int was = out_now;

	if ((out & GATE_EN) && (out & GATE_BRK)) fault = 1;
	if ((out ^ was) & GATE_DIR) {
		if (absd(v) >= V_STOPPED) fault = 1;
		dir_ms = now_ms;
	}
	if ((out & GATE_EN) && !(was & GATE_EN) && now_ms - dir_ms < DIR_SETUP_MS) fault = 1;
	out_now = out;
}

static int contact(int e)
{
	int steady = at_end[e];

	if (ev_kind[e] < 0) return steady;
	uint32_t el = t_ms - (uint32_t)ev_ms[e];
	const uint8_t *off = ev_kind[e] ? arr_off : dep_off;
	int n = ev_kind[e] ? (int)sizeof(arr_off) : (int)sizeof(dep_off);
	int st = ev_kind[e];   /* arrival starts made, departure starts open */
	int cur = -1;

	for (int i = 0; i < n; i++) {
		if (el >= off[i]) cur = (i % 2 == 0) ? st : !st;
	}
	if (el > off[n - 1]) return steady;
	return cur < 0 ? !st : cur;
}

int rig_closed_lim(void) { return contact(0); }
int rig_open_lim(void) { return contact(1); }
int rig_fault(void) { return fault; }
